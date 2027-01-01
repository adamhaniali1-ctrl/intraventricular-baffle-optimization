// Incompressible D3Q19, two relaxation times, scaled reference density 1.
// State stores deviations from rest. link[k] = incoming population address.
// Missing links reflect into the opposite direction. Balanced volumetric ports.
#include <cmath>
#include <vector>
#include <algorithm>
#include <cstdio>
using namespace std;
struct Pop {float f[19];};
struct Link {int a[19];};
template<int K> inline void pair_step(float* o,const float* f,float p,float q,float w,float we,float wo){
    float a=f[K], b=f[K+1];
    float relaxE=we*(w*(p+4.5f*q*q)-.5f*(a+b));
    float relaxO=wo*(w*3.f*q-.5f*(a-b));
    o[K]=a+relaxE+relaxO; o[K+1]=b+relaxE-relaxO;
}
extern "C" int solve(int n,Link* link,const float* src,float nu,int limit,int every,double tol,float *out,double *info){
    vector<Pop>A(n),B(n);
    vector<float>prev(4*n,0);
    float we=1.f/(.5f+3.f*nu),wo=1.f/(.5f+(.1875f/(3.f*nu)));
    int hits=0;
    for(int step=1;step<=limit;step++){
        const float *in=(const float*)A.data();
        bool check=step%every==0 || step==limit;
        double vel2=0,err2=0,pr2=0,perr2=0,mass=0;
        for(int i=0;i<n;i++){
            float f[19]; const int *a=link[i].a;
            for(int k=0;k<19;k++) f[k]=in[a[k]];
            float x=f[1]-f[2]+(f[7]-f[8])+(f[9]-f[10])+(f[11]-f[12])+(f[13]-f[14]);
            float y=f[3]-f[4]+(f[7]-f[8])-(f[9]-f[10])+(f[15]-f[16])+(f[17]-f[18]);
            float z=f[5]-f[6]+(f[11]-f[12])-(f[13]-f[14])+(f[15]-f[16])-(f[17]-f[18]);
            float rho=f[0];
            for(int k=1;k<19;k++)rho+=f[k];
            float p=rho-1.5f*(x*x+y*y+z*z);
            float *o=B[i].f;
            o[0]=f[0]+we*(p/3.f-f[0])+src[i];
            pair_step<1>(o,f,p,x,1.f/18,we,wo);
            pair_step<3>(o,f,p,y,1.f/18,we,wo);
            pair_step<5>(o,f,p,z,1.f/18,we,wo);
            pair_step<7>(o,f,p,x+y,1.f/36,we,wo);
            pair_step<9>(o,f,p,x-y,1.f/36,we,wo);
            pair_step<11>(o,f,p,x+z,1.f/36,we,wo);
            pair_step<13>(o,f,p,x-z,1.f/36,we,wo);
            pair_step<15>(o,f,p,y+z,1.f/36,we,wo);
            pair_step<17>(o,f,p,y-z,1.f/36,we,wo);
            if(check){
                float u[]={x,y,z,rho/3.f};
                for(int k=0;k<4;k++){
                    double d=u[k]-prev[4*i+k];
                    (k==3?perr2:err2)+=d*d;
                    (k==3?pr2:vel2)+=(double)u[k]*u[k];
                    out[4*i+k]=prev[4*i+k]=u[k];
                }
                mass+=rho;
            }
        }
        A.swap(B);
        if(check){
            double eu=sqrt(err2/(vel2+1e-40)), ep=sqrt(perr2/(pr2+1e-40));
            info[0]=eu;info[1]=ep;info[2]=mass/n;
            if(!isfinite(eu+ep))return -step;
            hits=(max(eu,ep)<tol)?hits+1:0;
            if(hits>=3)return step;
        }
    }
    return 0;
}
