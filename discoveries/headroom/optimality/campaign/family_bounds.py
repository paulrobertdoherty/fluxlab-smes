"""Exact conservative ceilings in SI. Derivation and coverage in BOUNDS.md."""
from fractions import Fraction as Q
from math import ceil

from common import HERE, table
from work_bound import LOW, TIE, STRUT


def estimates():
    # B (1 - B/Bc)/(1 + B/5) <= b everywhere on the positive critical domain.
    bc=Q('27.6')*(1-(Q('4.2')/18)**2)
    b=Q('2.2')
    assert (bc*(b/5-1))**2 < 4*b*bc
    density=8500
    jb=Q('.85')*2_000_000_000*b
    v=Q('.88')
    C=Q('1.25')
    # The two toroidal non-Fourier families are centred at the origin.
    # Helical length correction from Cauchy-Schwarz and the stored path length.
    assert Q(9,8)**2 > Q(5,4)
    for family,arm in [('modules',20),('helical',Q(45,2))]:
        yield family,density*v/(arm*jb)
    # All axial packs lie within z=+-25. At most two bore groups can contain
    # any individual winding. Positive radial moment is paid by its band.
    radial=C*TIE
    yield 'axial incl grouping edge cases',v*min(radial,density/(100*jb))
    # Transitive groups charge every sleeve at the largest tensile force.
    # Allow missing <=1e-10 m gaps and the 1e-10 m overlap tolerance.
    assert Q('.99999')*STRUT>=TIE
    # The separate winding floor uses an arm >= sqrt(20^2 + 50^2).
    assert 54**2 > 20**2+50**2
    yield 'axial transitive groups',v*(radial+density/(54*jb))
    # Truss force-length is checked against energy. Charge the positive
    # member work, plus separately priced pack and beam material.
    G_E=v/(35*Q('1.000001'))
    bearing=100_000_000
    beam_constant=Q('3.38e-9')
    assert beam_constant**2<=Q('1.5')/(1312000000*bearing)
    beam_per_J=1570*C*beam_constant*C*G_E**2*(LOW*3600)/(2*bearing*512)
    winding_per_J=1850*Q('.001')*C*G_E/bearing
    yield 'Fourier truss',v*TIE+beam_per_J+winding_per_J


if __name__=='__main__':
    table(HERE/'family_bounds.csv',(
        dict(domain=name,kg_per_j_lower=str(cost),upper_mWh_kg=ceil(1000/(cost*3600)))
        for name,cost in estimates()))
