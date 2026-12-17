# Invoice pipeline experiment

This branch explores whether existing `validate` and `llm` commands can support
an input-gated extraction workflow. It is a research example for discussion,
not a proposed new CLI command or contract format.

The production CLI is unchanged on this branch. Its base is upstream
`ce7c316486ff1b0d822e32c044299acdec269747` (17.3.3). Python 3.11+ and a built
`jsonschema` executable are required. The mock needs no third-party Python
packages, provider account or credentials.

## Run the checks

From the repository root on Linux or macOS:

```sh
python3 research/invoice-llm/check.py --binary ./build/src/jsonschema
```

On PowerShell, pass the path to your built executable:

```powershell
py research/invoice-llm/check.py --binary .\build\src\Release\jsonschema.exe
```

The Windows invocation is supplied for convenience; it was not tested locally.
The test starts an ephemeral loopback HTTP server, invokes the actual CLI,
counts requests and closes the server in a `finally` block.

| Scenario | CLI outcome | Requests made for that scenario |
| --- | --- | --- |
| `invoiceText` is a number | Input validation fails, exit 2, empty success stdout | 0 |
| Valid source, schema-valid answer | Exit 0, extracted document on stdout | 1 |
| Valid source, generated total is a string | Output schema fails, exit 2, empty success stdout | 1 |
| Valid source, generated numeric total is wrong | Exit 0 under the declared schema | 1 |

The last case is a deliberate negative control. The static output schema permits
120 even though the source states 102. Correct copying would require a separate
trusted comparison or source-derived constraints. No general semantic-correctness
claim follows from the successful schema validation.

## How the composition works

1. Read the input text once.
2. Pass that text to `jsonschema validate input.schema.json - --json`.
3. Stop immediately if validation fails.
4. Append the same text to `prompt.txt` and call
   `jsonschema llm output.schema.json --ask ... --url ... --model ... --json`.
5. Forward failures to stderr and preserve the CLI exit code. On success,
   extract `document` from the CLI report and print it on stdout.

`run.py` resolves the example's files relative to its own location, so the current
working directory does not select a different schema. The model and URL remain
explicit arguments. The example intentionally targets an unauthenticated local
mock. It has no hosted-provider credential configuration or automatic retries.
The prompt and data travel in a subprocess argument, as required by the current
`--ask` interface. Use only the supplied synthetic invoice in this experiment.

## Findings for the proposal

The workflow is expressible with two existing commands and a small wrapper.
This experiment does **not** establish a need for a new contract language.

The composition requires explicit handling in two places:

- A failed `validate --json` puts its validation report on stdout. A failed
  `llm --json` also puts document diagnostics on stdout. The wrapper must route
  each failed subprocess report to stderr to keep its own stdout suitable for
  downstream consumers expecting only an accepted invoice.
  With stdin input, `validate --json` also emits its instance identifier on
  stderr. Combining those streams does not produce a single JSON document.
  An initial assertion that parsed the combined error as JSON failed during
  this experiment; the check was corrected to inspect the diagnostic text.
- Both input and output schema failures exit 2. The wrapper knows which stage
  failed from the subprocess it invoked. That is manageable and is not a request
  to change the existing exit codes.

There was no reference-resolution discrepancy established in this example.
It uses self-contained schemas. There are no performance measurements or live
model results. The mock demonstrates control flow, rather than extraction quality.

| Current composition | Optional integrated feature, if a larger use case justifies it |
| --- | --- |
| Wrapper loads files and tracks input versus output stage | One reviewed configuration could declare those files and expose an explicit stage in diagnostics |
| Wrapper routes failed subprocess reports and extracts accepted `document` | A pipeline mode could offer a documented success-only stdout contract |
| Local mock counts requests around invalid input | The same zero-request rule would be a required integration test |

Those possible benefits must be weighed against maintaining another public
configuration and command interface. For this small example, the wrapper is
sufficient. Bring additional real workflows to Juan before proposing that API.

## Verification scope

The executable used locally was built from the base above plus the separate
trailing-content diagnostic change. The invoice experiment uses none of that
change's new diagnostic fields and needs no new CLI API. The check asserts
request counts, return codes, successful JSON, invalid-output rejection and the
wrong-but-schema-valid control. Hosted providers, Windows/macOS execution and
MCP integration were not exercised here.
