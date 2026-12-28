# FluxLab magnet optimization

**Two [H100-selected five-ring frames](../../gpu/o2d/H100.md) exceed 21 Wh/kg in the decoupled O2d model.** The [364-sector design](wheel_h100.json) delivers at least [21.14792 Wh/kg](wheel_h100_certificate.json) with 15.02 mm minimum strut clearance. The [284-sector alternative](wheel_h100_balance.json) delivers at least [21.01721 Wh/kg](wheel_h100_balance_certificate.json) while improving the previous split frame’s minimum loaded stiffness and all three routing bounds. Both use fixed hardware at k = 32, 48, 64, 96 and 128. See [reproduction instructions](../../gpu/o2d/README.md).

The [previous split frame](FORK.md) delivers 20.78058 Wh/kg. The [earlier uniform design](WHEEL.md) scored 21.118715 Wh/kg with overlapping strut ends. All these designs still need engineered joints, stabilization at zero current and a physical means of accommodating about 151 mm of radial travel. [The strand length calculation](FORK.md#conductor-motion) explains why direct bonding fails. Positive tangent stiffness under frozen loads does not establish dynamic stability.

The first study paused on 2026-12-24. The continuation stopped at the user's request on 2026-12-26 local time. Original revision 9767fa78ff2056ded973283b2684d145ac3fee04. The production solver is unchanged. This study uses an isolated driver. [DOMAIN.md](DOMAIN.md) records the comparison, exclusions, limits and 0.05 Wh/kg gap goal. [120 integrated solver evaluations](evaluations.csv) have [replay requests](requests.json) for 38 configurations. The 80 eligible rows are individual mesh passes, including controls and repeated hardware. Failed solves and out-of-band runs remain in the table. Analytical and interval results are separate.

## Reference O1 results

**20 Wh/kg across refinements remains open in the reference O1 model.** The best single coarse run reached 20.195022 Wh/kg. The reversed four-ring representation scored 20.163221 at 128 segments and 18.248865 at 256 and 18.672185 at 512, with separate sizing. A conservative common inventory for the two refined solutions gives 14.5042 Wh/kg. Fixed pickup assumptions limit the 256-segment case to at most 19.060 Wh/kg even with relaxed global connectivity. [The checkpoint](O1_CHECKPOINT.md) details the masses, conditional bounds and unfinished work. There is no verified win over the entire toroidal family.

| Case | Wh/kg | What this establishes |
|---|---:|---|
| Eight- and ten-wrap controls | 17.8967 / 17.8908 | Level 10 with 128 stations each. The order switches on level 7. |
| wrap0161n128 | 18.1075 | Level 10. The unchanged winding misses the energy band on level 7. |
| W066 | 18.0895–18.1910 | Levels 7–10, one drive and fill, supports resized on each level. |
| roundA3_086 | 18.5364 | 640 segments. The 320-segment run scored 15.8590. Both runs resize the truss. |
| four_ringsO1 | 17.9707 / 18.4368 | Same four unlinked rings, 256 / 512 segments. The finer LP used the extended iteration cap. |
| matched_half / matched_scaled | 17.4635 / 18.0058 | Same four-ring winding, 112 stations, 224 / 448 segments. Mean interval 1.083 m versus 1.053 / 1.142 for the controls. |

The [native axial shells](NATIVE.md) have a fixed eleven-pack lower bound of 4.367886 Wh/kg over levels 7–10. A four-pack case gives ≥6.385950 over 9–10 only.

### Direct frames

[O2a](CERTIFICATE.md) attains 21.5702946520–21.5702954766 Wh/kg within a fixed two-by-two-cell geometry. Its four-by-four ceiling falls below 19.592. [O2b](WIDE.md) holds the same hardware on five grids at 20.2839–20.2881 but fails [loaded stability](STABILITY.md). [O2c](BRACED.md) also fails, with a negative stiffness mode at all five resolutions, slack ties and conflicting cable routes.

[Bounds](BOUNDS.md) cap the control geometries at 18.834 and 18.692 with common installed hardware, adjustable drive and fill, fixed pickup rays and the stated load boxes. [Attainment](ATTAINMENT.md) is open for O1. The coarse covering bounds U are 3,125 Wh/kg for the toroidal union and 13,888.889 for all declared O1 families. With the conservative four-level lower bound the latter gap is at most 13,884.522 Wh/kg. The stronger transitive-bore shell bound is 205.253. No verified T lower bound is claimed. Other shapes and support laws outside the boxes have no covering bound here. The precise O2a gap is only 0.0000008245 within that slice. The Lean check covers the conditional compact maximum theorem.

## Winding and support topology

[Topology records](topology.csv) distinguish current direction, angular and poloidal turns, projected crossing counts, pairwise links and structural connectivity. [topology.py](topology.py) snaps centerlines to a 10⁻¹⁰ m lattice and uses integer oriented crossings in a rational oblique view, rejecting endpoint ambiguities. See the [signed crossing convention](https://scholar.harvard.edu/files/gerig/files/knotnotes.pdf#page=14). The controls have six pairwise links of magnitude 8 or 10. The circular stacks have zero and separate planar disks. The harmonic arrays also have zero pairwise links. Equal link numbers alone do not imply congruence. The two direct frames transmit force by assumption between the beams and pin system, without common endpoints. Pin connectivity alone is insufficient for stability.

[Six duplicate tests](representations.csv) match Cartesian and contour descriptions of the same toroids. [Array signatures](array_duplicates.csv) compare radius and centered height profiles up to relabeling, axial reversal and common harmonic sign. The [142 alternative layouts](linked_screen.csv) include chains, [trefoils](https://mathworld.wolfram.com/TrefoilKnot.html), two-lobed curves, contour-equivalent braids and paired hybrids. All failed initial geometry or local tests. No fine shortlist survived. The 384 array and 340 contour/discrete proposals and the 516 module/helix screens are searches, not covers. See the corresponding parameter files, coarse and fine CSVs, and [shell screens](toroid_screen.csv).

[O3](relax.py) used 1,200 trials of azimuthal current and support fractions on an annulus of width 0.97 m around 19.31 m, eight 0.675 m layers and two radial cells. Closed azimuthal currents have zero divergence and no normal boundary flux. Softened magnetostatics, critical current, material volume, pressure and balanced free bars are enforced in the screen. Its [lightest layout](relaxed.json) was 580.447 t. It omits beams and uses local fill, so there is no inference about bounds. [Block reconstruction](reconstruction.csv) initially failed bearing near 166 MPa. A blended grade with restored finite packs and O1 supports scored 14.550 and 16.617 on two resized runs.

## Session status

The [braced audit](BRACED.md) is complete. The [shared-hub fork](FORK.md) passes the loaded tests. Run `python3 -B "$d/wheel_verify.py" wheel_fork` after the environment setup below to verify the fixed design. The remaining O1 replays and searches are paused. No new Lean theorem or separate material sensitivity was needed for the loaded O2d result.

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

## Resume the interrupted reference runs

On the original laptop retain the environment above and the local thermal wrapper. The first command resumes the unfinished order comparison. Completed results are cached. The last certificate command checks the saved inputs alone when run without arguments.

```bash
python3 target/optimality/quiet.py 19 python3 -B "$d/order.py" orderA4_010:2,4 roundA3_086-rev:1,2,4 roundA4_010-rev:2,4
python3 target/optimality/quiet.py 18 python3 -B "$d/wrap_refine.py" W060:10,7,8,9 W067:10,7,8,9
python3 target/optimality/quiet.py 17 python3 -B "$d/o1_shapes.py" search
python3 target/optimality/quiet.py 17 python3 -B "$d/o1_shapes.py" select
python3 target/optimality/quiet.py 18 python3 -B "$d/o1_contour.py"
python3 target/optimality/quiet.py 16 python3 -B "$d/summary.py"
python3 target/optimality/quiet.py 16 python3 -B "$d/topology.py"
python3 target/optimality/quiet.py 17 python3 -B "$d/o1_inventory.py"
python3 target/optimality/quiet.py 16 python3 -B "$d/o1_certify.py" four_rings-rev_x4:10 roundA3_086_640:10 four_ringsO1_512_extended:10 W066:7,8,9,10 wrap0161n128:10
```

The graded and contour commands generate shortlists. Run the surviving cases with the same scripts using `name:1,2,4` for graded rings or `name:10,7,8,9` for contours before updating the ledger again. The wrapper is a machine-local utility under the ignored target directory. The underlying campaign scripts also run directly with the stated dependencies.
