# FluxLab optimality checkpoint

Paused at the user's request on 2026-12-24 Pacific time. All campaign processes stopped. Original revision 9767fa78ff2056ded973283b2684d145ac3fee04. The production solver is unchanged. This study uses an isolated driver. [DOMAIN.md](DOMAIN.md) records the comparison, exclusions, limits and 0.05 Wh/kg gap goal. [111 integrated solver evaluations](evaluations.csv) have [replay requests](requests.json) for 35 configurations. The 71 eligible rows are individual mesh passes, including controls and repeated hardware. Failed solves and out-of-band runs remain in the table. Analytical and interval results are separate.

**20 Wh/kg remains open in the reference O1 model.** Unlinked coaxial windings beat the two control examples on some numerical meshes. There is no verified win over the entire toroidal family or a demonstrated 20 Wh/kg machine.

| Case | Wh/kg | What this establishes |
|---|---:|---|
| Eight- and ten-wrap controls | 17.8967 / 17.8908 | Level 10 with 128 stations each. The order switches on level 7. |
| wrap0161n128 | 18.1075 | Level 10. The unchanged winding misses the energy band on level 7. |
| roundA3_086 | 18.5364 | Highest eligible O1 row, 640 segments. The 320-segment run scored 15.8590. Both runs resize the truss. |
| four_ringsO1 | 17.9707 / 18.4368 | Same four unlinked rings, 256 / 512 segments. The finer LP used the extended iteration cap. |
| matched_half / matched_scaled | 17.4635 / 18.0058 | Same four-ring winding, 112 stations, 224 / 448 segments. Mean interval 1.083 m versus 1.053 / 1.142 for the controls. |
| [Native axial shells](NATIVE.md) | ≥4.367886 | Verified fixed eleven-pack assembly over levels 7–10. A four-pack case gives ≥6.385950 over 9–10 only. |
| [O2a direct-cell model](CERTIFICATE.md) | 21.5702946520–21.5702954766 | Attained optimum in one fixed two-by-two-cell geometry. At four-by-four cells its ceiling drops below 19.592. |
| [O2b projected frame](WIDE.md) | 20.2839–20.2881 | Same support sizes on five transverse grids. Fails the additional [loaded stability test](STABILITY.md). |
| O2c prestressed braces | 20.0104–20.0146 | Static balance and member checks only. Independent full-frame tangent check pending. |

[Bounds](BOUNDS.md) cap the control geometries at 18.834 and 18.692 with common installed hardware, adjustable drive and fill, fixed pickup rays and the stated load boxes. [Attainment](ATTAINMENT.md) is open for O1. The coarse covering bounds U are 3,125 Wh/kg for the toroidal union and 13,888.889 for all declared O1 families. With the conservative four-level lower bound the latter gap is at most 13,884.522 Wh/kg. The stronger transitive-bore shell bound is 205.253. No verified T lower bound is claimed. Other shapes and support laws outside the boxes have no covering bound here. The precise O2a gap is only 0.0000008245 within that slice. The Lean check covers the conditional compact maximum theorem.

## Winding and support topology

[Topology records](topology.csv) distinguish current direction, angular and poloidal turns, projected crossing counts, pairwise links and structural connectivity. [topology.py](topology.py) snaps centerlines to a 10⁻¹⁰ m lattice and uses integer oriented crossings in a rational oblique view, rejecting endpoint ambiguities. See the [signed crossing convention](https://scholar.harvard.edu/files/gerig/files/knotnotes.pdf#page=14). The controls have six pairwise links of magnitude 8 or 10. The circular stacks have zero and separate planar disks. The harmonic arrays also have zero pairwise links. Equal link numbers alone do not imply congruence. The two direct frames transmit force by assumption between the beams and pin system, without common endpoints. Pin connectivity alone is insufficient for stability.

[Six duplicate tests](representations.csv) match Cartesian and contour descriptions of the same toroids. [Array signatures](array_duplicates.csv) compare radius and centered height profiles up to relabeling, axial reversal and common harmonic sign. The [142 alternative layouts](linked_screen.csv) include chains, [trefoils](https://mathworld.wolfram.com/TrefoilKnot.html), two-lobed curves, contour-equivalent braids and paired hybrids. All failed initial geometry or local tests. No fine shortlist survived. The 384 array and 340 contour/discrete proposals and the 516 module/helix screens are searches, not covers. See the corresponding parameter files, coarse and fine CSVs, and [shell screens](toroid_screen.csv).

[O3](relax.py) used 1,200 trials of azimuthal current and support fractions on an annulus of width 0.97 m around 19.31 m, eight 0.675 m layers and two radial cells. Closed azimuthal currents have zero divergence and no normal boundary flux. Softened magnetostatics, critical current, material volume, pressure and balanced free bars are enforced in the screen. Its [lightest layout](relaxed.json) was 580.447 t. It omits beams and uses local fill, so there is no inference about bounds. [Block reconstruction](reconstruction.csv) initially failed bearing near 166 MPa. A blended grade with restored finite packs and O1 supports scored 14.550 and 16.617 on two resized runs.

## Next check and exact stop state

[braced.json](braced.json) adds 60,416 carbon ties in 152 symmetry groups at 1 MPa initial tension to the unchanged wide design. [braced.py](braced.py) balances the changed loads and checks member limits. The [five static enclosures](braced_certificate.json) charge 24,708.936 kg for ties and 1,832,540.480 kg total. The least spare mass is 953.108 kg. Initial tension changes the assumptions of the unloaded-brace exclusion. [brace_fit.py](brace_fit.py) is a numerical candidate generator. No certification of global stability is claimed.

**Resume first with the braced tangent test.** Use the saved signed lower forces and EA values in comparison_N_EA. Add the tie stiffness from every orbit. Check all angular harmonics 0–64, both midplane parities and remove the three translations. Verify positive definiteness with outward arithmetic. Confirm achievable initial tension, compatibility, joint mass, crossings and winding-to-frame transfer. A tie can span 39.78 m. No conductor routing or hardware safety claim follows from the static checks.

The interrupted jobs were wrap_refine.py and two order.py replays. [Partial toroid results](wrap_partial.csv) include W066, W060 and W067 as energy-matched screens only. No ranking credit. The order study reverses parameter and current together to test support selection on the same physical winding. Its integrated results are pending. No periodic jobs or commits were created.

## Local reproduction

From the repository root use the existing ignored cache or install NumPy 2.2.6 and SciPy 1.15.3 locally. The driver requires Rust, g++, and libClp.so.1. Control material data and inputs come from the sibling bundle_sweep directory. The interval verifiers require enabled assertions. The wide and native field kernels require little-endian IEEE binary64. The numerical fit uses SciPy.

```bash
d=discoveries/headroom/optimality/campaign
export PYTHONPATH="target/optimality/python:$d" OPENBLAS_NUM_THREADS=1
python3 -B "$d/build.py"
python3 -B "$d/summary.py" all
python3 -B "$d/summary.py"
python3 -B "$d/topology.py"
python3 -B "$d/work_bound.py" --graph
python3 -B "$d/family_bounds.py"
python3 -B "$d/native.py" --compare stack0933 stack0931 four11071 four11944 four10309 two02397 two01221 two03284
python3 -B "$d/certificate.py" --cover
python3 -B "$d/slice.py"
python3 -B "$d/pack_bound.py"
python3 -B "$d/wide.py"
python3 -B "$d/wide.py" 2 4 8 16
python3 -B "$d/braces.py"
python3 -B "$d/brace_bound.py"
python3 -B "$d/braced.py"
bash "$d/check_lean.sh"
```

On a clean checkout build the older control driver first with python3 -B discoveries/headroom/independent_supports/build.py after cargo build --locked --release --lib. The Lean script expects the already installed matching Lean and mathlib trees under target/optimality/lean. Full solver results are cached in target/optimality/raw and target/bundle_sweep. The graph bound can be checked from saved inputs without either cache. The [formal check log](lean-check.txt) records the tool versions.

When requested, restart the interrupted work from the same environment.

```bash
python3 -B "$d/wrap_refine.py"
python3 -B "$d/wrap_refine.py" W066:10,7,8,9
python3 -B "$d/order.py" four_rings-rev:1,2,4 four_rings-orig:1 orderA4_010:1,2,4
python3 -B "$d/order.py" roundA3_086-rev:1,2,4 roundA4_010-rev:2,4
python3 -B "$d/summary.py"
python3 -B "$d/topology.py"
```
