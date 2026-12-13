# FluxLab toroids, December 4–11, 2026

**The strongest retained result is 17.73 Wh/kg at 36.68 MWh.** The modeled assembly lost 584 tonnes compared with the six-turn version at the same energy. The current layout has little room for extra load. The simulations leave open how far a different winding and structure could go with the same materials.

![Eight dated toroid milestones and the mass breakdown for the four matched-energy Nb₃Sn designs](progress.png)

The [timeline](milestones.csv) uses the first two campaign commits' author dates, the local headroom note's save time, then local solver output save times. All are Pacific time. The horizontal steps represent selected milestones. Their spacing does not measure elapsed research time. The first four designs differ in capacity, conductor or resolution. The reduced-fill NbTi entry comes from section 2 of `ENERGY_DENSITY_HEADROOM_ANALYSIS.txt`. Its energy estimate assumes unchanged inductance and 85% of the original current.

The last four use Nb₃Sn at 4.2 K, carbon composite beams and ties, titanium struts, a 40 m envelope and mesh level 10. The experimental [independent-support study](../independent_supports/README.md) separates the station count from the winding pitch for the last two. A 17.93 Wh/kg alternative exceeded the 100 MPa bearing limit in intermediate mesh screens and was set aside. The 480- and 512-station designs swap rank on the coarser mesh. The model omits refrigeration, cryostat, shielding, leads, protection and power conversion. Actual installed Wh/kg would be lower for the same stored energy.

## Can geometry counteract magnetic forces?

Yes, in two ways. [Force-balanced helical windings](https://tus.elsevierpure.com/en/publications/force-balanced-coil-for-large-scale-smes/) can offset inward forces with outward hoop forces. A support layout can also shorten the distance over which a member carries a load. Both help when they reduce the mass needed to carry the remaining stresses.

There is a fundamental constraint. The field energy density in vacuum and the magnetic pressure scale are both given by B²/(2μ₀). Cancel the field in a storage region and its energy goes away too. The [magnetic virial theorem](https://doi.org/10.1109/TASC.2002.1018522) relates the stored energy of an isolated magnet to the integral of its internal stresses. A vanishing net force on a whole winding can coexist with large local forces. In the 480-station run the first [bundle](bundle_loads.csv) has essentially zero net force and about 91.9 MPa peak bearing stress. The 15.34 T peak gives a magnetic pressure scale of 93.6 MPa. FluxLab calculates contact pressure separately from local forces and contact area.

The [pitch-only test](../variable_pitch/README.md) lowered peak field from 13.60 to 13.35 T, but added 52.8 t of struts and dropped from 14.01 to 13.60 Wh/kg at level 7. The clearer success was **load distribution**. At level 10, holding the newer three-bundle winding and its magnetic loads fixed, moving from 360 to 480 support stations saved 106.8 t and raised specific energy from 16.86 to 17.73 Wh/kg. The 17.26 bar in the graph uses the earlier winding. Both newest winding designs use zero pitch modulation.

## What would 20 Wh/kg take?

### More current, same mass and shape

For a current multiplier r, the field scales with r. Stored energy, electromagnetic forces and the decoupled model's bearing pressure scale with r². The [current calculation](current_limits.py) holds the winding's bend strain fixed and scales its bearing strain by r². It applies the [critical current model](../../../src/solver.rs#L93) per bundle and reproduces all four saved baseline margins. This is a sensitivity calculation with unchanged geometry. Some structural members already reach their factored compression or buckling limits at baseline.

| Level 10 result | 480 stations | 512 stations |
|---|---:|---:|
| Present modeled current margin | 22.6% | 20.5% |
| Current increase to reach the study's 15% margin floor | 1.79% | 1.57% |
| Current increase to reach zero current margin | 4.74% | 5.29% |
| Current increase to reach 100 MPa bearing stress | 4.10% | 14.80% |
| **Current increase needed for 20 Wh/kg** | **6.22%** | **6.61%** |
| Modeled current margin at 20 Wh/kg | −9.0% | −6.1% |
| Bearing stress at 20 Wh/kg | 104.1 MPa | 86.2 MPa |

The model's 26.1 T cutoff at 4.2 K is where allowable current vanishes. As current rises, so do field and strain, reducing the current the cable can carry. The margin at today's field cannot be spent as an equal percentage of additional current. The actual cable would need [measurements under load](https://www.nature.com/articles/s41598-021-86563-x). FluxLab uses [assumed material properties](../../../docs/REFERENCES.md).

### Less mass, same energy

For the 480-station case, 36,678,531 Wh divided by 20 Wh/kg gives a mass budget of 1,833.9 t. The present 2,069.2 t assembly must lose **235.3 t**.

For each strut the minimum section under pure compression is its force divided by the allowable stress. Summing over all titanium members gives a minimum mass of ρC/σ, where C is the sum of absolute compressive forces times their member lengths. The [truss model](../../../src/truss.rs#L426) uses ρ = 4,420 kg/m³ and σ = 828/1.5 = 552 MPa. The saved struts give C = 47.70 GN·m, which I checked against their individual stresses, areas and lengths.

Even if buckling required no extra material, these struts would weigh at least 382.0 t, down from 429.2 t. That saves at most **47.2 t** and yields **18.14 Wh/kg** with the same forces, spans and all other masses fixed. The remaining 188.1 t must come from other changes. The headroom note's 321 Wh/kg carbon benchmark assumes ideal loading of tensile material alone. It excludes the winding and all compression members.

### A design test worth running

I would start with 512 stations. It gives up 0.13 Wh/kg for a reduction in peak bearing stress from 92.3 to 75.9 MPa at level 10. Vary the contour and pitch to reduce the amount of compression while using the carbon ties efficiently. For each unit of force times span, the titanium needs about 6.7 times as much mass as a carbon tie even before buckling. Compare total mass at matched energy, counting connections and bracing. Recheck a single fixed structure on several meshes with loads integrated over each support span.

The [mass calculations](mass_limits.csv) give a way to judge the size of the challenge. Let T and C be the tensile and compressive force-length sums, V = T − C, and E the stored energy in joules. With fixed winding and beam mass M₀, fixed V and ideal members, mass is M₀ + aV + (a + b)C, where a = 1,570/(1.312 × 10⁹) for the strain-limited ties and b = 4,420/(552 × 10⁶) for the struts. For 20 Wh/kg the budget is E/72,000 kg. At 512 stations C/E would need to fall from 0.431 to at most 0.288. At 480 stations it would have to fall from 0.361 to 0.207. A negative threshold means the fixed masses and ideal ties already exceed the budget. These estimates hold the solver's V fixed, which differs from E by 5.7% for the 480-station case. They do not prove any such geometry is feasible.

## Reproduction

From the repository root, run the following commands with Python 3, Pycairo and the Lato fonts installed. The second command uses the winding files from the two earlier studies and the saved [bundle measurements](bundle_loads.csv). It writes [current_limits.csv](current_limits.csv). Current factors are ratios to the starting current and margins are fractions.

```sh
python3 -B discoveries/headroom/progress/plot.py
python3 -B discoveries/headroom/progress/current_limits.py
```

The [matched-capacity study](../README.md), [pitch evaluations](../variable_pitch/evaluations.csv) and [support evaluations](../independent_supports/evaluations.csv) give the original cases. For the mass table, use the level-10 full results' `tension_virial_j` and negated `compression_virial_j` as T and C. The corresponding beam, tie and strut masses appear in the support evaluations.
