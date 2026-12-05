/* ------------------------------------------------------------------ *
 * State
 * ------------------------------------------------------------------ */
let picked = [];          // catalogue entries, in the order chosen
const MAX_PARAMS = 15;    // each parameter costs its own queries; see runExtract
let filtered = [];        // current combobox matches
let activeIdx = -1;
let lastRun = null;       // {rows, cols, meta} of the last successful extraction
let sortState = {key:'resources', dir:-1};

