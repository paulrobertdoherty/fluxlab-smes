import Mathlib.Topology.Order.Compact
import Mathlib.Topology.Algebra.Field
import Mathlib.Topology.Instances.Real.Lemmas

/-!
Conditional result for the bounded joint design model. Each discrete branch
may have a different finite number of coordinates. The tag is part of a design.
The proof does not assert any FluxLab implementation satisfies the hypotheses.
-/

open Set

namespace FluxLab

variable {B : Type} [Finite B] (n : B → ℕ)
abbrev Coordinates (b : B) := Fin (n b) → ℝ

def feasible (lo hi : ∀ b, Coordinates n b)
    (tests : ∀ b, Set (Coordinates n b)) (b : B) : Set (Coordinates n b) :=
  Set.Icc (lo b) (hi b) ∩ tests b

theorem attained
    (lo hi : ∀ b, Coordinates n b)
    (tests : ∀ b, Set (Coordinates n b))
    (energy mass : ∀ b, Coordinates n b → ℝ)
    (closedTests : ∀ b, IsClosed (tests b))
    (contE : ∀ b, ContinuousOn (energy b) (feasible n lo hi tests b))
    (contM : ∀ b, ContinuousOn (mass b) (feasible n lo hi tests b))
    (floor : ℝ) (pos : 0 < floor)
    (lower : ∀ b, ∀ x ∈ feasible n lo hi tests b, floor ≤ mass b x)
    (witness : ∃ b, (feasible n lo hi tests b).Nonempty) :
    ∃ b, ∃ x ∈ feasible n lo hi tests b,
      ∀ c, ∀ y ∈ feasible n lo hi tests c, energy c y / mass c y ≤ energy b x / mass b x := by
  let F := feasible n lo hi tests
  let score := fun b (x : Coordinates n b) => energy b x / mass b x
  have compact : ∀ b, IsCompact (F b) := fun b => isCompact_Icc.inter_right (closedTests b)
  have cont : ∀ b, ContinuousOn (score b) (F b) := fun b =>
    (contE b).div (contM b) (fun x hx => (lt_of_lt_of_le pos (lower b x hx)).ne')
  let scores := ⋃ b, score b '' F b
  have covered : IsCompact scores :=
    isCompact_iUnion (fun b => (compact b).image_of_continuousOn (cont b))
  have ne : scores.Nonempty := by
    obtain ⟨b,x,hx⟩ := witness
    exact ⟨score b x, mem_iUnion.mpr ⟨b, mem_image_of_mem (score b) hx⟩⟩
  obtain ⟨z,hz,hmax⟩ := covered.exists_isMaxOn ne continuousOn_id
  obtain ⟨b,hb⟩ := mem_iUnion.mp hz
  obtain ⟨x,hx,rfl⟩ := hb
  refine ⟨b,x,hx,?_⟩
  intro c y hy
  exact hmax (show score c y ∈ scores from
    mem_iUnion.mpr ⟨c, mem_image_of_mem (score c) hy⟩)

#print axioms attained

end FluxLab
