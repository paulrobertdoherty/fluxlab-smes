// Trace arc length with RK4 in FluxLab's own regularized Biot–Savart field.
use fluxlab::{em::Mesh, model::Pack};
type P = [f64;3];
fn advance(p:P,d:P,h:f64)->P { std::array::from_fn(|i| p[i]+h*d[i]) }
fn main() {
    let packs:Vec<Pack>=serde_json::from_reader(std::io::stdin()).unwrap();
    let mesh=Mesh::new(&packs,10);
    let direction=|p| {
        let b=mesh.field_at(p);
        let mag=b.iter().map(|x| x*x).sum::<f64>().sqrt();
        (b.map(|v| v/mag),mag)
    };
    let mut lines=Vec::new();
    for i in 0..42 {
        let phi=i as f64*2.39996323;
        let r=if i<24 {0.25+0.047*i as f64} else {2.25+0.16*(i-24) as f64};
        let a=i as f64*1.71;
        let rho=17.83978+r*phi.cos();
        let p=[rho*a.cos(),rho*a.sin(),r*phi.sin()];
        let mut halves=[vec![],vec![]];
        for (half,h) in [(-1.,-0.105),(1.,0.105)] {
            let idx=(half>0.) as usize;
            let mut q=p;
            for step in 0..620 {
                let (u,b)=direction(q);
                if b<0.012 || q[2].abs()>7.0 || q[0].hypot(q[1])>24.2 {break;}
                if idx==1 || step>0 {halves[idx].push([q[0],q[1],q[2],b]);}
                let (v,_)=direction(advance(q,u,h/2.));
                let (w,_)=direction(advance(q,v,h/2.));
                let (x,_)=direction(advance(q,w,h));
                q=advance(q,std::array::from_fn(|j|u[j]+2.*(v[j]+w[j])+x[j]),h/6.);
            }
        }
        halves[0].reverse();
        lines.push([halves[0].as_slice(),halves[1].as_slice()].concat());
    }
    serde_json::to_writer(std::io::stdout(),&lines).unwrap();
}
