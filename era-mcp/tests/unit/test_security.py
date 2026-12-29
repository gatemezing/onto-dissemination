"""Credentials, read-only checks and the HTTP client, with no network (httpx.MockTransport)."""
import base64

import httpx
import pytest
from rdflib.plugins.sparql.parser import parseQuery

from era_mcp import credentials
from era_mcp.config import Settings
from era_mcp.readonly import NotReadOnly, has_top_limit, query_form, with_limit
from era_mcp.sparql import Client, EndpointError

PASSWORD = "s3cret-Pa55"
SELECT_JSON = {"head": {"vars": ["x"]}, "results": {"bindings": [{"x": {"type": "literal", "value": str(i)}} for i in range(5)]}}


# ------------------------------------------------------------ credentials

def test_secret_never_prints():
    s = credentials.Secret(PASSWORD)
    assert PASSWORD not in repr(s) and PASSWORD not in str(s) and PASSWORD not in f"{s}"
    c = credentials.Credential("reader", s, "test")
    assert PASSWORD not in repr(c)
    assert PASSWORD not in str(c.describe())


def test_repository_credential_wins_over_environment_wide():
    env = {"ERA_UAT_USER": "wide", "ERA_UAT_PASSWORD": "a",
           "ERA_UAT_EVR_KG_USER": "evr", "ERA_UAT_EVR_KG_PASSWORD": PASSWORD}
    c = credentials.resolve("uat", "EVR-KG", env)
    assert c.user == "evr" and c.password.reveal() == PASSWORD
    assert credentials.resolve("uat", "VKM-KG", env).user == "wide"
    assert credentials.resolve("prod", "EVR-KG", env) is None


def test_password_file(tmp_path):
    f = tmp_path / "pw"
    f.write_text(PASSWORD + "\n")
    c = credentials.resolve("uat", "EVR-KG", {"ERA_UAT_USER": "u", "ERA_UAT_PASSWORD_FILE": str(f)})
    assert c.password.reveal() == PASSWORD and "PASSWORD_FILE" in c.source


def test_user_without_password_is_an_error_that_names_the_variables():
    with pytest.raises(credentials.CredentialError) as e:
        credentials.resolve("uat", "EVR-KG", {"ERA_UAT_EVR_KG_USER": "u"})
    assert "ERA_UAT_EVR_KG_PASSWORD" in str(e.value)


def test_redact():
    assert credentials.redact(f"echo {PASSWORD} back", credentials.Secret(PASSWORD)) == "echo *** back"


def test_open_register_never_gets_a_credential():
    s = Settings()
    env = {"ERA_PROD_USER": "u", "ERA_PROD_PASSWORD": PASSWORD}
    assert s.credential(s.register("prod", "rinf-plus"), env) is None
    assert s.credential(s.register("prod", "EVR-KG"), env).user == "u"


def test_credentials_disabled_over_http_unless_allowed():
    env = {"ERA_UAT_USER": "u", "ERA_UAT_PASSWORD": PASSWORD}
    shared = Settings(transport="streamable-http")
    assert shared.credential(shared.register("uat", "EVR-KG"), env) is None
    allowed = Settings(transport="streamable-http", allow_shared_credentials=True)
    assert allowed.credential(allowed.register("uat", "EVR-KG"), env).user == "u"


def test_unknown_environment_or_repository():
    s = Settings()
    with pytest.raises(ValueError):
        s.register("dev2", "rinf-plus")
    with pytest.raises(ValueError):
        s.register("prod", "ERATV-KG")  # closed in PROD: not a register this server lists there


# ------------------------------------------------------------ read-only

@pytest.mark.parametrize("q", [
    "SELECT * WHERE { ?s ?p ?o }",
    "ASK { ?s ?p ?o }",
    "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }",
    "DESCRIBE <http://data.europa.eu/949/>",
    'SELECT * WHERE { ?s ?p "DELETE WHERE { ?s ?p ?o } SERVICE <http://evil/>" }',
    "SELECT * WHERE { SERVICE <repository:OCR-KG> { ?s ?p ?o } }",
    # a variable or a property named service is not a SERVICE clause
    "SELECT ?service ?name WHERE { ?service <http://xmlns.com/foaf/0.1/name> ?name }",
    "PREFIX dct: <http://purl.org/dc/terms/> SELECT ?x WHERE { ?x dct:service dct:title }",
    # one line, with a '#' in an IRI or a string before SERVICE (rdflib 7.6 cannot parse these as they are)
    "PREFIX owl: <http://www.w3.org/2002/07/owl#> SELECT * WHERE { ?s a owl:Class . "
    "SERVICE <repository:OCR-KG> { ?s ?p ?o } }",
    'SELECT * WHERE { ?s ?q "a#b" . SERVICE <repository:OCR-KG> { ?s ?p ?o } } # a comment',
])
def test_read_only_accepted(q):
    query_form(q)


@pytest.mark.parametrize("q", [
    "DELETE WHERE { ?s ?p ?o }",
    "INSERT DATA { <a:b> <a:c> <a:d> }",
    "DROP ALL",
    "SELECT * WHERE { SERVICE <https://evil.example/sparql> { ?s ?p ?o } }",
    "SELECT * WHERE { SERVICE ?endpoint { ?s ?p ?o } }",
    "LOAD <https://evil.example/x.ttl>",
    "CLEAR ALL",
    "INSERT { ?s ?p 1 } WHERE { ?s ?p ?o }",
    "SELECT * WHERE { ?s ?p ?o } ; DROP ALL",
    # SERVICE that a text search missed: no space, after a '#' IRI, between ''' in comments, a prefixed name
    "SELECT * WHERE { SERVICE<https://evil.example/sparql> { ?s ?p ?o } }",
    "SELECT * WHERE { ?s a <http://x.example/o#C> . SERVICE <https://evil.example/sparql> { ?s ?p ?o } }",
    "# '''\nSELECT * WHERE { SERVICE <https://evil.example/sparql> { ?s ?p ?o } }\n# '''",
    "PREFIX x: <https://evil.example/> SELECT * WHERE { SERVICE x:sparql { ?s ?p ?o } }",
    "SELECT * WHERE { { SELECT ?s WHERE { SERVICE SILENT <https://evil.example/> { ?s ?p ?o } } } }",
])
def test_read_only_refused(q):
    with pytest.raises(NotReadOnly):
        query_form(q)


def test_top_limit():
    assert has_top_limit("SELECT * WHERE { ?s ?p ?o } LIMIT 10")
    assert has_top_limit("SELECT * WHERE { ?s ?p ?o } LIMIT 10 OFFSET 20")
    assert not has_top_limit("SELECT * WHERE { { SELECT ?s WHERE { ?s ?p ?o } LIMIT 5 } ?s ?q ?v }")
    assert has_top_limit("SELECT * WHERE { ?s ?p ?o } OFFSET 20 LIMIT 10")
    assert has_top_limit("SELECT * WHERE { ?s ?p ?o } LIMIT 10 VALUES ?s { <http://a.example/> }")
    assert not has_top_limit('SELECT * WHERE { ?s ?p "LIMIT 10" } # LIMIT 10')


def test_limit_goes_before_a_trailing_values_clause():
    q = 'SELECT ?u WHERE { ?op <http://data.europa.eu/949/uopid> ?u VALUES ?x { 1 } }\nvalues ?u { "DE000KK" }'
    out = with_limit(q, 11)
    assert out.index("LIMIT 11") < out.rindex("values ?u")
    parseQuery(out)  # still a query
    assert with_limit("SELECT * WHERE { ?s ?p ?o } # end", 5).endswith("\nLIMIT 5")
    assert with_limit("SELECT * WHERE { ?s ?p ?o } LIMIT 3", 5) is None


# ------------------------------------------------------------ client

def recorder(status=200, json_body=None, headers=None):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json=json_body if json_body is not None else SELECT_JSON, headers=headers)

    return seen, httpx.MockTransport(handler)


async def test_closed_register_sends_basic_auth_only_there():
    seen, transport = recorder()
    env = {"ERA_UAT_USER": "reader", "ERA_UAT_PASSWORD": PASSWORD}
    c = Client(Settings(), transport=transport, environ=env)
    await c.query("uat", "EVR-KG", "SELECT ?x WHERE { ?x ?p ?o }")
    await c.query("uat", "VKM-KG", "SELECT ?x WHERE { ?x ?p ?o }")
    expected = "Basic " + base64.b64encode(f"reader:{PASSWORD}".encode()).decode()
    assert seen[0].headers.get("authorization") == expected
    assert "authorization" not in seen[1].headers


async def test_answer_never_contains_the_password():
    seen, transport = recorder()
    c = Client(Settings(), transport=transport, environ={"ERA_UAT_USER": "reader", "ERA_UAT_PASSWORD": PASSWORD})
    a = await c.query("uat", "EVR-KG", "SELECT ?x WHERE { ?x ?p ?o }")
    assert PASSWORD not in str(a.as_dict())
    assert a.provenance["authenticated"] is True and a.provenance["workbench"] is None


async def test_401_without_credentials_says_what_to_set():
    seen, transport = recorder(status=401, json_body={})
    c = Client(Settings(), transport=transport, environ={})
    with pytest.raises(EndpointError) as e:
        await c.query("uat", "EVR-KG", "ASK { ?s ?p ?o }")
    assert e.value.kind == "unauthorised" and "ERA_UAT_EVR_KG_USER" in str(e.value)


async def test_401_with_credentials_names_the_user_not_the_password():
    seen, transport = recorder(status=401, json_body={})
    c = Client(Settings(), transport=transport, environ={"ERA_UAT_USER": "reader", "ERA_UAT_PASSWORD": PASSWORD})
    with pytest.raises(EndpointError) as e:
        await c.query("uat", "EVR-KG", "ASK { ?s ?p ?o }")
    assert "reader" in str(e.value) and PASSWORD not in str(e.value)


async def test_credentials_not_sent_over_plain_http():
    seen, transport = recorder()
    s = Settings(hosts={"prod": "http://graph.example", "uat": "http://graph.example", "tst": "http://graph.example"})
    c = Client(s, transport=transport, environ={"ERA_UAT_USER": "u", "ERA_UAT_PASSWORD": PASSWORD})
    with pytest.raises(EndpointError) as e:
        await c.query("uat", "EVR-KG", "ASK { ?s ?p ?o }")
    assert e.value.kind == "refused" and not seen


async def test_no_redirect_with_credentials():
    seen, transport = recorder(status=302, json_body={}, headers={"location": "https://elsewhere.example/x"})
    c = Client(Settings(), transport=transport, environ={"ERA_UAT_USER": "u", "ERA_UAT_PASSWORD": PASSWORD})
    with pytest.raises(EndpointError):
        await c.query("uat", "EVR-KG", "ASK { ?s ?p ?o }")
    assert len(seen) == 1  # the redirect was not followed with the Authorization header


async def test_limit_added_and_cut_reported():
    seen, transport = recorder()
    c = Client(Settings(), transport=transport)
    a = await c.query("prod", "rinf-plus", "SELECT ?x WHERE { ?x ?p ?o }", max_rows=3)
    body = seen[0].content.decode()
    assert "LIMIT+4" in body or "LIMIT%204" in body
    assert a.truncated and len(a.rows) == 3 and a.provenance["limit_added"]


async def test_400_is_a_bad_request():
    seen, transport = recorder(status=400, json_body={})
    c = Client(Settings(), transport=transport)
    with pytest.raises(EndpointError) as e:
        await c.query("prod", "rinf-plus", "SELECT ?s WHERE { ?s nosuchprefix:x ?o }")
    assert e.value.kind == "bad_request" and len(seen) == 1  # not retried


async def test_update_never_reaches_the_endpoint():
    seen, transport = recorder()
    c = Client(Settings(), transport=transport)
    with pytest.raises(NotReadOnly):
        await c.query("prod", "rinf-plus", "DELETE WHERE { ?s ?p ?o }")
    assert not seen
