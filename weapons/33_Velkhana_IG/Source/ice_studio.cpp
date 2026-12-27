// Ice studio. Box intersection, BVH and area light sampling adapted from the
// armory's 32_Nergigante_Hammer/Source/footfall_studio.cpp.
// Perspective / orthographic, cold softboxes, enamel transmission and violet emission.
// Camera-space +Z points toward the eye. All surface lighting is linear RGB.
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <thread>
#include <vector>

namespace {
using std::min;
using std::max;
struct V {
    float x,y,z;
    float operator[](int i) const {return i==0?x:i==1?y:z;}
    V operator+(V v) const {return {x+v.x,y+v.y,z+v.z};}
    V operator-(V v) const {return {x-v.x,y-v.y,z-v.z};}
    V operator*(V v) const {return {x*v.x,y*v.y,z*v.z};}
    V operator*(float a) const {return {x*a,y*a,z*a};}
};
constexpr V white{1,1,1}, eye{0,0,1};
inline float dot(V u,V v){return u.x*v.x+u.y*v.y+u.z*v.z;}
inline V cross(V u,V v){return {u.y*v.z-u.z*v.y,u.z*v.x-u.x*v.z,u.x*v.y-u.y*v.x};}
inline float sat(float a){return std::clamp(a,0.f,1.f);}
inline float length(V v){return std::sqrt(dot(v,v));}
inline V unit(V v){return v*(1.f/length(v));}
inline float sq(float x){return x*x;}
inline float fifth(float x){return x*sq(sq(x));}
inline V low(V a,V b){return {min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
inline V high(V a,V b){return {max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
inline V abs3(V a){return {std::abs(a.x),std::abs(a.y),std::abs(a.z)};}
inline V inverse(V d){
    auto inv=[](float a){return std::abs(a)<1.e-10f?1.e10f:1.f/a;};
    return {inv(d.x),inv(d.y),inv(d.z)};
}
struct Face {V p,u,v; float x,y,w,h;};
struct Material {V base,n;float rough,metal,transmit; V emit;};
struct Box {
    V centre,half,axis[3],radius;
    const Face *faces;
    explicit Box(const Face *f):faces(f){
        // Blockbench face order east, west, up, down, south, north.
        const auto& s=f[4];
        axis[0]=unit(s.u);
        axis[1]=unit(s.v)*-1;
        axis[2]=unit(cross(axis[0],axis[1]));
        half={length(s.u)*.5f,length(s.v)*.5f,length(f[0].u)*.5f};
        centre=s.p+(s.u+s.v)*.5f-axis[2]*half.z;
        radius=abs3(axis[0])*half.x+abs3(axis[1])*half.y+abs3(axis[2])*half.z+white*.0001f;
    }
    V local(V v) const {return {dot(axis[0],v),dot(axis[1],v),dot(axis[2],v)};}
};
struct Node {V lo,hi;int first,end,skip;};
struct Hit {float t;const Face *f=nullptr;};
struct Scene {
    std::vector<Box> cubes;
    std::vector<Node> nodes;
    int build(int a,int b){
        Node node{white*1e5f,white*-1e5f,a,b,0};
        for(int i=a;i<b;++i){
            const auto &c=cubes[i];
            node.lo=low(node.lo,c.centre-c.radius);
            node.hi=high(node.hi,c.centre+c.radius);
        }
        int id=nodes.size();
        nodes.push_back(node);
        if(b-a>3){
            V w=node.hi-node.lo;
            int axis=w.x>w.y?0:1; if(w.z>w[axis]) axis=2;
            int m=(a+b)/2;
            std::nth_element(cubes.begin()+a,cubes.begin()+m,cubes.begin()+b,
                 [axis](const Box& c,const Box& d){return c.centre[axis]<d.centre[axis];});
            nodes[id].end=a;
            build(a,m);build(m,b);
        }
        nodes[id].skip=nodes.size();
        return id;
    }
    // Ray intervals against bounding boxes, then exact local cuboid slabs.
    template<bool shadow>
    Hit cast(V p,V d,float limit)const {
        Hit hit{limit};
        V idir=inverse(d);
        for(int i=0;i<int(nodes.size());){
            const auto &n=nodes[i];
            V a=(n.lo-p)*idir,b=(n.hi-p)*idir;
            V l=low(a,b),h=high(a,b);
            if(max(max(l.x,l.y),max(l.z,0.f))>min(min(h.x,h.y),min(hit.t,h.z))){
                i=n.skip; continue;
            }
            ++i;
            for(int j=n.first;j<n.end;++j){
                const Box &s=cubes[j];
                V o=s.local(s.centre-p),dir=s.local(d),recip=inverse(dir);
                a=(o-s.half)*recip;b=(o+s.half)*recip;
                l=low(a,b);h=high(a,b);
                float near=max(max(l.x,l.y),l.z);
                if(max(0.f,near)>=min(min(h.x,h.y),min(h.z,hit.t))) continue;
                if(shadow) return Hit{near,s.faces};
                if(near<0) continue;
                int k=near==l.x?0:near==l.y?1:2;
                hit={near,s.faces+2*k+(dir[k]>0)};
            }
        }
        return hit;
    }
};

struct Lamp {
    V d,col,u,v;
    Lamp(V direction,V colour,float radius):d(unit(direction)),col(colour){
        u=unit(cross(d,eye))*radius; v=cross(d,u);
    }
};
const Lamp lights[]={
    {{-.52f,.93f,.72f},{1.49f,1.38f,1.32f},.36f},
    {{.95f,.51f,-.53f},{.88f,1.28f,2.12f},.34f},
    {{-.82f,-.18f,-.56f},{.82f,.76f,1.51f},.27f},
    {{.66f,-.53f,.87f},{.21f,.27f,.46f},.54f}
};
struct Film {
    Scene world;
    const Material *tex;
    int stride,samples;
    std::vector<V> disk;
    Film(const Face *quads,int count,const Material *texture,int size,int taps):
        tex(texture),stride(size),samples(taps) {
        for(int i=0;i<count;++i)world.cubes.emplace_back(quads+6*i);
        world.build(0,count);
        for(int i=0;i<taps;i++){
            float phi=i*2.39996323f, r=std::sqrt((i+.5f)/taps);
            disk.push_back({r*std::cos(phi),r*std::sin(phi),std::sqrt(1-r*r)});
        }
    }
    // Trace the transmitted component into the next layer, sampling its painted
    // colour. Approximate the interior of each glazed facet as one interface.
    V through(V p,V n,V view)const{
        float eta=1.f/1.31f, nv=sat(dot(view,n));
        V d=n*(eta*nv-std::sqrt(1-eta*eta*(1-nv*nv)))-view*eta;
        auto hit=world.cast<false>(p+d*.0025f,d,3.5f);
        if(!hit.f) return V{.095f,.19f,.39f}*(1+.72f*d.y);
        const auto &f=*hit.f;
        V q=p+d*(hit.t+.0025f)-f.p;
        int x=int(f.x)+int(f.w*std::clamp(dot(q,f.u)/dot(f.u,f.u),0.f,.99999f));
        int y=int(f.y)+int(f.h*std::clamp(dot(q,f.v)/dot(f.v,f.v),0.f,.99999f));
        const auto &m=tex[y*stride+x];
        return m.base*V{.64f,.87f,1.14f}+m.emit;
    }
    V shade(V p,const Face& f,int seed,V view,unsigned char &glow)const{
        V u=unit(f.u),v=unit(f.v)*-1,g=unit(cross(u,v));
        float w=length(f.u),h=length(f.v);
        float dx=std::clamp(dot(p-f.p,u),0.f,w),dy=std::clamp(dot(f.p-p,v),0.f,h);
        int x=int(f.x)+min(int(f.w)-1,int(dx/w*f.w));
        int y=int(f.y)+min(int(f.h)-1,int(dy/h*f.h));
        Material m=tex[y*stride+x];
        // Narrow highlight from the lip of a square cut. Shading only.
        float edge=.022f;
        float X=sat(1-(w-dx)/edge)-sat(1-dx/edge);
        float Y=sat(1-dy/edge)-sat(1-(h-dy)/edge);
        V n=unit(u*(m.n.x+.36f*X)+v*(m.n.y+.36f*Y)+g*m.n.z);
        float nv=max(.04f,dot(n,view)),a2=sq(sq(m.rough)),k=sq(1+m.rough)/8;
        V albedo=m.base*(1-m.metal), f0=white*(.035f*(1-m.metal))+m.base*m.metal;
        V offset=p+g*.0015f;
        // Decorrelate the quadrature angle between adjacent camera samples.
        unsigned pattern=unsigned(seed)*747796405u+2891336453u;
        pattern=((pattern>>((pattern>>28u)+4u))^pattern)*277803737u;
        float theta=6.2831853f*(float((pattern^(pattern>>22u))>>12)/1048576.f);
        float cs=std::cos(theta),sn=std::sin(theta);
        V s=u*cs+v*sn,t=v*cs-u*sn;
        float ao=0;
        for(V a:disk){
            V d=s*a.x+t*a.y+g*a.z;
            Hit hit=world.cast<true>(offset,d,3.f);
            ao+=hit.f?0.f:1.f;
        }
        ao=.13f+.87f*ao/samples;
        V color{};
        for(auto &l:lights){
            float ng=dot(g,l.d),nl=dot(n,l.d);
            if(ng<-.15f||nl<=0) continue;
            float vis=0;
            V r=l.u*cs+l.v*sn,b=l.v*cs-l.u*sn;
            for(V a:disk){
                V d=l.d+r*a.x+b*a.y;
                if(dot(g,d)>0 && !world.cast<true>(offset,d,80.f).f) vis+=1;
            }
            V half=unit(l.d+view);
            V F=f0+(white-f0)*fifth(1-dot(half,view));
            // Finite softbox width broadens the microfacet highlight.
            float spread=a2+.35f*dot(l.u,l.u)*(1-a2);
            float D=spread/sq(1+sq(sat(dot(n,half)))*(spread-1));
            float G=.25f/((nv*(1-k)+k)*(nl*(1-k)+k));
            color=color+(albedo*(white-F)+F*(D*G))*l.col*(nl*vis/samples);
        }
        float sky=.5f+n.y*.5f;
        V fill=V{.19f,.21f,.32f}*(1-sky)+V{.37f,.43f,.58f}*sky;
        // Reflected strip boxes and the dark gap between them.
        V r=n*(2*dot(n,view))-view;
        float hi=std::exp(-sq((r.y+.27f*r.x-.42f)/(.06f+m.rough*.41f)));
        float lo=std::exp(-sq((r.x-.18f*r.y+.71f)/(.04f+m.rough*.35f)));
        V env=m.base*(V{.18f,.22f,.38f}+white*(.48f*sky)
            +V{1.2f,1.23f,1.3f}*hi+V{.5f,.7f,.95f}*lo)*m.metal;
        V fresnel=V{.42f,.59f,.97f}*(.42f*fifth(1-nv)*(1-.75f*m.rough));
        V surface=color*(.42f+.58f*ao)+(albedo*fill+env+fresnel+white*.0008f)*ao;
        if(m.transmit>.001f){
            float t=m.transmit*(1-fifth(1-nv));
            surface=surface*(1-t)+through(p,n,view)*t;
        }
        glow=(unsigned char)(255*sat(m.emit.z*5.f));
        return surface+m.emit*1.66f;
    }
};
inline unsigned char encode(float a) {
    const float shoulder=.56f;
    float q=max(0.f,a-shoulder);
    a=min(shoulder,a)+(1-shoulder)*q/(q+1-shoulder);
    return (unsigned char)std::round(255*sat(a<.0031308f?12.92f*a:1.055f*std::pow(a,1/2.4f)-.055f));
}
}
extern "C" void expose(const Face *faces,int count,const Material *tex,int stride,
                       int w,int h,float scale,float lens,int samples,unsigned char* rgba) {
    Film scene(faces,count,tex,stride,samples);
    std::atomic<int> line(0);
    auto render=[&](){
        for(;;){
            int y=line.fetch_add(1);
            if(y>=h) break;
            for(int x=0;x<w;x++){
                V origin{(x+.5f-w*.5f)/scale,(h*.5f-y-.5f)/scale,120};
                V dir{0,0,-1};
                if(lens>0){
                    dir=unit(V{origin.x,origin.y,-lens});
                    origin={0,0,lens};
                }
                auto hit=scene.world.cast<false>(origin,dir,240);
                if(!hit.f)continue;
                int i=y*w+x;
                auto *out=rgba+5*i;
                V c=scene.shade(origin+dir*hit.t,*hit.f,i,dir*-1,out[4]);
                out[0]=encode(c.x);out[1]=encode(c.y);out[2]=encode(c.z);out[3]=255;
            }
        }
    };
    std::vector<std::thread> pool;
    for(unsigned i=1;i<min(8u,std::thread::hardware_concurrency());++i) pool.emplace_back(render);
    render();
    for(auto &th:pool) th.join();
}


// Fast motion proof. Evaluate the same directional rig per painted texel and
// resolve 2x2 coverage for the visible surfaces. No stochastic shadows in motion.
extern "C" void proof(const Face *faces,int count,const Material *tex,int stride,
                      int w,int h,float scale,unsigned char* rgb){
    std::vector<float> depth(w*h,-1.e6f);
    std::vector<int> hits(w*h,-1);
    std::vector<V> lut;
    for(int i=0;i<count;i++){
        auto &f=faces[i];
        float det=f.u.y*f.v.x-f.u.x*f.v.y;
        if(det<1.e-7f)continue;
        V u=unit(f.u),v=unit(f.v)*-1,g=unit(cross(u,v));
        int start=lut.size();
        for(int j=0;j<int(f.h);j++)for(int k=0;k<int(f.w);k++){
            const Material &m=tex[(int(f.y)+j)*stride+int(f.x)+k];
            V n=unit(u*m.n.x+v*m.n.y+g*m.n.z);
            float sky=.5f+.5f*n.y;
            V intensity=V{.31f,.34f,.46f}+white*(sky*.22f);
            V spec{};
            for(const auto& l:lights){
                float diffuse=sat(dot(l.d,n));
                intensity=intensity+l.col*(diffuse*.76f);
                float t=sat(dot(n,unit(eye+l.d)));
                float sharp=1.f/(.09f+sq(m.rough));
                spec=spec+l.col*(diffuse*sharp*.48f/sq(1+sharp*3.f*(1-t)));
            }
            V shine=m.base*(.34f+.55f*sky);
            V c=m.base*intensity*(1-m.metal)+shine*m.metal
                  +(m.base*m.metal+white*(.04f*(1-m.metal)))*spec+m.emit*1.66f;
            lut.push_back({float(encode(c.x)),float(encode(c.y)),float(encode(c.z))});
        }
        V lo=f.p+low(f.u,V{})+low(f.v,V{}),hi=f.p+high(f.u,V{})+high(f.v,V{});
        int x0=max(0,int(w*.5f+lo.x*scale)), x1=min(w,int(w*.5f+hi.x*scale)+1);
        int y0=max(0,int(h*.5f-hi.y*scale)), y1=min(h,int(h*.5f-lo.y*scale)+1);
        for(int y=y0;y<y1;y++){
            float dy=(h*.5f-y-.5f)/scale-f.p.y;
            for(int x=x0;x<x1;x++){
                float dx=(x+.5f-w*.5f)/scale-f.p.x;
                float a=(dy*f.v.x-dx*f.v.y)/det,b=(dx*f.u.y-dy*f.u.x)/det;
                if(a<0||b<0||a>=1||b>=1)continue;
                float z=f.p.z+a*f.u.z+b*f.v.z;
                int pos=y*w+x;
                if(z>depth[pos]){
                    depth[pos]=z;
                    hits[pos]=start+int(b*f.h)*int(f.w)+int(a*f.w);
                }
            }
        }
    }
    for(int y=0;y<h;y+=2)for(int x=0;x<w;x+=2){
        int p=y*w+x;
        if((hits[p]&hits[p+1]&hits[p+w]&hits[p+w+1])<0)continue;
        unsigned char* out=rgb+3*(y*w/4+x/2);
        V base{float(out[0]),float(out[1]),float(out[2])},sum{};
        for(int j:{p,p+1,p+w,p+w+1})sum=sum+(hits[j]<0?base:lut[hits[j]]);
        for(int k=0;k<3;k++)out[k]=(unsigned char)(.25f*sum[k]+.5f);
    }
}
