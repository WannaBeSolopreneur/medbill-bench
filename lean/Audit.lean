import Lean
import FairBill
/-!
Lists the axioms behind every constant of the project: `lake env lean Audit.lean`, run by
`python -m medbill_bench.v4.lean_check`. It is not part of the proofs. `--private` adds the held-out cases as one more import.
-/
open Lean

run_cmd do
  let env ← getEnv
  for mod in env.header.moduleNames, data in env.header.moduleData do
    unless [`FairBill, `FairBillPrivate].contains mod.getRoot do continue
    for name in data.constNames do
      let some info := env.find? name | throwError "{name} is not in the environment"
      let kind := match info with
        | ConstantInfo.axiomInfo _ => "axiom"
        | ConstantInfo.thmInfo _ => if name.isInternalDetail then "other" else "theorem"
        | ConstantInfo.opaqueInfo _ => "opaque"
        | _ => "other"
      let axioms ← collectAxioms name
      IO.println s!"AUDIT {kind} {name} {(axioms.map toString).toList}"
