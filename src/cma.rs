//! Rank-one/rank-mu CMA-ES in normalized box coordinates with cumulative
//! step-size adaptation. The symmetric eigensystem also whitens the CSA path.
use crate::optimizer::{Bound, Random, Scored};
#[derive(Clone)]
pub(crate) struct Cma {
    mean: Vec<f64>,
    covariance: Vec<Vec<f64>>,
    axes: Vec<Vec<f64>>,
    scales: Vec<f64>,
    pc: Vec<f64>,
    ps: Vec<f64>,
    sigma: f64,
    generation: usize,
}
impl Cma {
    pub fn new(mean: Vec<f64>) -> Self {
        let n = mean.len();
        let eye: Vec<Vec<_>> = (0..n)
            .map(|i| (0..n).map(|j| if i == j { 1. } else { 0. }).collect())
            .collect();
        Self {
            mean,
            covariance: eye.clone(),
            axes: eye,
            scales: vec![1.; n],
            pc: vec![0.; n],
            ps: vec![0.; n],
            sigma: 0.25,
            generation: 0,
        }
    }
    pub fn sample(&self, rng: &mut Random) -> Vec<f64> {
        let z: Vec<_> = self
            .mean
            .iter()
            .map(|_| {
                (-2. * rng.next().max(1e-16).ln()).sqrt()
                    * (std::f64::consts::TAU * rng.next()).cos()
            })
            .collect();
        self.mean
            .iter()
            .enumerate()
            .map(|(i, v)| {
                let delta: f64 = (0..z.len())
                    .map(|j| self.axes[i][j] * self.scales[j] * z[j])
                    .sum();
                let x = (v + self.sigma * delta).rem_euclid(2.);
                if x > 1. {
                    2. - x
                } else {
                    x
                }
            })
            .collect()
    }
    pub fn update(&mut self, bounds: &[Bound], batch: &[Scored]) {
        let dim = self.mean.len();
        let n = dim as f64;
        if dim == 0 || batch.len() < 2 {
            return;
        }
        let mut ranked: Vec<_> = batch.iter().collect();
        ranked.sort_by(|a, b| {
            b.fitness
                .total_cmp(&a.fitness)
                .then(a.trial.id.cmp(&b.trial.id))
        });
        let mu = ranked.len() / 2;
        let mut w: Vec<_> = (1..=mu)
            .map(|i| ((mu as f64 + 0.5) / i as f64).ln())
            .collect();
        let sum: f64 = w.iter().sum();
        for v in &mut w {
            *v /= sum;
        }
        let me = 1. / w.iter().map(|v| v * v).sum::<f64>();
        let cc = (4. + me / n) / (n + 4. + 2. * me / n);
        let cs = (me + 2.) / (n + me + 5.);
        let c1 = 2. / ((n + 1.3).powi(2) + me);
        let cm = (1. - c1).min(2. * (me - 2. + 1. / me) / ((n + 2.).powi(2) + me));
        let damp = 1. + 2. * (((me - 1.) / (n + 1.)).sqrt() - 1.).max(0.) + cs;
        let chi = n.sqrt() * (1. - 1. / (4. * n) + 1. / (21. * n * n));
        let y: Vec<Vec<_>> = ranked[..mu]
            .iter()
            .map(|p| {
                bounds
                    .iter()
                    .enumerate()
                    .map(|(i, b)| {
                        if b.max > b.min {
                            ((p.trial.values[i] - b.min) / (b.max - b.min) - self.mean[i])
                                / self.sigma
                        } else {
                            0.
                        }
                    })
                    .collect()
            })
            .collect();
        let step: Vec<_> = (0..dim)
            .map(|i| w.iter().zip(&y).map(|(w, y)| w * y[i]).sum::<f64>())
            .collect();
        let white: Vec<_> = (0..dim)
            .map(|j| (0..dim).map(|i| self.axes[i][j] * step[i]).sum::<f64>() / self.scales[j])
            .collect();
        for i in 0..dim {
            self.mean[i] = (self.mean[i] + self.sigma * step[i]).clamp(0., 1.);
            self.ps[i] = (1. - cs) * self.ps[i]
                + (cs * (2. - cs) * me).sqrt()
                    * self.axes[i]
                        .iter()
                        .zip(&white)
                        .map(|(a, b)| a * b)
                        .sum::<f64>();
        }
        self.generation += 1;
        let len = self.ps.iter().map(|x| x * x).sum::<f64>().sqrt();
        let active = len / (1. - (1. - cs).powf(2. * self.generation as f64)).sqrt()
            < (1.4 + 2. / (n + 1.)) * chi;
        for i in 0..dim {
            self.pc[i] = (1. - cc) * self.pc[i]
                + if active {
                    (cc * (2. - cc) * me).sqrt() * step[i]
                } else {
                    0.
                };
        }
        for i in 0..dim {
            for j in 0..dim {
                self.covariance[i][j] = (1. - c1 - cm
                    + if active { 0. } else { c1 * cc * (2. - cc) })
                    * self.covariance[i][j]
                    + c1 * self.pc[i] * self.pc[j]
                    + cm * w.iter().zip(&y).map(|(w, y)| w * y[i] * y[j]).sum::<f64>();
            }
        }
        self.sigma = (self.sigma * (cs / damp * (len / chi - 1.)).exp()).clamp(1e-9, 2.);
        self.decompose();
    }
    fn decompose(&mut self) {
        let mut a = self.covariance.clone();
        let n = a.len();
        for i in 0..n {
            self.axes[i].fill(0.);
            self.axes[i][i] = 1.;
        }
        for _ in 0..32 {
            let mut done = true;
            for p in 0..n {
                for q in p + 1..n {
                    if a[p][q].abs() < 1e-14 * (a[p][p] * a[q][q]).sqrt().max(1e-20) {
                        continue;
                    }
                    done = false;
                    let angle = 0.5 * (2. * a[p][q]).atan2(a[q][q] - a[p][p]);
                    let (s, c) = angle.sin_cos();
                    for r in &mut a {
                        let x = r[p];
                        let y = r[q];
                        r[p] = c * x - s * y;
                        r[q] = s * x + c * y;
                    }
                    for j in 0..n {
                        let x = a[p][j];
                        let y = a[q][j];
                        a[p][j] = c * x - s * y;
                        a[q][j] = s * x + c * y;
                    }
                    for r in &mut self.axes {
                        let x = r[p];
                        let y = r[q];
                        r[p] = c * x - s * y;
                        r[q] = s * x + c * y;
                    }
                }
            }
            if done {
                break;
            }
        }
        for i in 0..n {
            self.scales[i] = a[i][i].max(1e-18).sqrt();
        }
    }
}
