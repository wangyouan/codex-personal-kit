import Lean
import Papers.Holmstrom1979.SignalModel
import Papers.KamenicaGentzkow2011.InducedBeliefs

namespace Incentives
open Papers.Holmstrom1979

-- A consequence of the feasible set and the payoff-only optimum.
-- This does not assert that every informative signal yields a strict gain.
theorem no_payoff_only_improvement {Y : Type*} [MeasurableSpace Y]
    (M : SignalModel Y) (s t : ℝ → ℝ) (a b : ℝ)
    (hs : M.IsSecondBest s a) :
    ¬ M.StrictlyParetoDominates (payoffOnly t) b s a := by
  intro gain
  obtain ⟨hc, hi, ha, hp, hu⟩ := gain
  have feasible : M.IsFeasible (payoffOnly t) b :=
    ⟨hc, hi, le_trans hs.1.2.2.1 (le_of_lt hu), ha⟩
  exact (not_lt_of_ge (hs.2 t b feasible)) hp
end Incentives
