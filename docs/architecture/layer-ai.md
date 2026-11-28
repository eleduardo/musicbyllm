# AI layer

> **Summary:** A skill (`skills/bass-tone/`) that turns a song request, or an existing preset plus feedback, into one schema-valid preset per requested device. It never touches a device or storage.
> **Status:** proposed (plans 0006–0007). Develop it with `tools/tonelab` (plan 0005) against the simulators (plans 0004b, 0004a).

## Inputs and outputs

| Mode | Input | Output |
|---|---|---|
| create | `intent` (song, artist, player, style notes) + target schema ids | one preset per schema id |
| refine | current preset + feedback ("less boomy") | a complete replacement preset + a one-line change note |
| explain | a preset | plain-language description of the tone |

## Progressive disclosure inside the skill

- `SKILL.md`: the workflow, output rules and validation loop. It is device-agnostic and short.
- `references/<device id>.md`: generated from the catalog. It lists blocks, enums and ranges, plus hand-written *tone guidance* (what each type sounds like, sane ranges). The agent loads only the files for the requested devices.
- `references/<device id>.schema.json`: a copy of the device schema, used for self-checking.

## Rules

- The output must validate against the schema. If it doesn't, the caller rejects it and re-asks with the errors.
- No cross-device "translation". Each device's preset is generated from the **intent**.
- Evaluate with fixed prompts (`skills/bass-tone/evals/`) and keep a small regression set.
