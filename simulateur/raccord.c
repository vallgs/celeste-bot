// raccord <monde> <cibles> <graine> <secondes> <combien> : depuis le point de depart, cherche une courte suite de touches qui rejoint un trajet connu
// cibles : une ligne par image du trajet : numero x y vx vy dashs. On rejoint l'une d'elles, a la meme position et a la meme vitesse.
#include "madeline.h"
#include <time.h>
typedef struct{int id;float x,y,vx,vy;int d;}Cible; static Cible C[4096]; static int nc; static uint64_t gr;
static inline uint64_t R(void){gr^=gr<<13;gr^=gr>>7;gr^=gr<<17;return gr;} static inline int al(int n){return R()%n;}
static double tps(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
#define S 9
typedef struct{short n[S],k[S];int m;float cout;int t,cib;}Suite;
static const short DIR[9]={0,KR,KL,KU,KD,KR|KU,KL|KU,KR|KD,KL|KD};
static Etat E0; static int TM=110;
static void piece(short*n,short*k){int h=al(10);short d=DIR[al(3)==0?al(9):al(3)]; if(h<3){*n=1+al(24);*k=d;}else if(h<6){*n=1+al(18);*k=d|KJ;}else if(h<9){*n=2+al(16);*k=DIR[al(9)]|KX|(al(7)?0:KDM);}else{*n=1+al(14);*k=d|KG;}}
static float ecart(const Etat*s,const Cible*c){float dx=fabsf(s->x+s->rx-c->x),dy=fabsf(s->y+s->ry-c->y); if(dx>60||dy>60)return 1e6f; float a=dx+dy*1.5f+.35f*fabsf(s->vx-c->vx)+.25f*fabsf(s->vy-c->vy); if(s->dashes!=c->d)a+=25; return a;}
static void juger(Suite*q){q->cout=1e9f; Etat s=E0; int t=0; int avant=0;
  for(int i=0;i<q->m&&t<TM;i++)for(int j=0;j<q->n[i]&&t<TM;j++,t++){int k=q->k[i]; int kk=k&~KDM; if((k&KX)&&!(avant&KX))kk|=PX|(k&KDM); if((k&KJ)&&!(avant&KJ))kk|=PJ; avant=k; pas(&s,kk); if(s.dead||s.won)return;
    if(s.st!=NORMAL||s.freeze>0||(k&(KX|KJ)))continue; for(int c=0;c<nc;c++){float e=ecart(&s,&C[c])+t*.004f; if(e<q->cout){q->cout=e;q->t=t+1;q->cib=c;}}}}
int main(int a,char**v){charger(v[1]);FILE*F=fopen(v[2],"r");while(fscanf(F,"%d%f%f%f%f%d",&C[nc].id,&C[nc].x,&C[nc].y,&C[nc].vx,&C[nc].vy,&C[nc].d)==6)nc++;fclose(F);
  gr=88172645463325252ull*(2*atoi(v[3])+1);double fin=tps()+atof(v[4]);int K=atoi(v[5]);naitre(&E0);Suite*B=calloc(K+1,sizeof(Suite));int nb=0;
  while(tps()<fin){Suite q={.m=2+al(4)};for(int i=0;i<q.m;i++)piece(&q.n[i],&q.k[i]);juger(&q);if(q.cout>1e8f)continue;
    float T=8;int rien=0;Suite m=q;for(int it=0;it<6000&&rien<1800;it++,T*=.9985f){Suite p=q;int h=al(12),i=al(p.m);
      if(h<5)p.n[i]=p.n[i]+(al(2)?1:-1)*(1+al(al(3)?2:8));else if(h<7)p.k[i]=(p.k[i]&(KX|KJ|KG|KDM))|DIR[al(9)];else if(h<8)piece(&p.n[i],&p.k[i]);else if(h<9&&p.m<S){for(int j=p.m;j>i;j--){p.n[j]=p.n[j-1];p.k[j]=p.k[j-1];}p.m++;piece(&p.n[i],&p.k[i]);}else if(h<10&&p.m>1){for(int j=i;j<p.m-1;j++){p.n[j]=p.n[j+1];p.k[j]=p.k[j+1];}p.m--;}else if(p.m>1){int j=al(p.m);int d=1+al(3);p.n[i]+=d;p.n[j]-=d;}
      if(p.n[i]<1)p.n[i]=1; for(int j=0;j<p.m;j++)if(p.n[j]<1)p.n[j]=1; juger(&p); if(p.cout<q.cout||(p.cout<1e8f&&(R()&0xffff)/65536.f<expf((q.cout-p.cout)/T)))q=p; if(q.cout<m.cout-.001f){m=q;rien=0;}else rien++;}
    int ou=nb;for(int i=0;i<nb;i++)if(C[B[i].cib].id==C[m.cib].id&&abs(B[i].t-m.t)<2){ou=i;if(B[i].cout<=m.cout)ou=-1;break;} if(ou<0)continue; if(ou==nb){if(nb<K)nb++;else{ou=0;for(int i=1;i<nb;i++)if(B[i].cout>B[ou].cout)ou=i;if(B[ou].cout<=m.cout)continue;}} B[ou]=m;}
  for(int i=0;i<nb;i++){printf("%.3f %d %d ",B[i].cout,C[B[i].cib].id,B[i].t);for(int j=0;j<B[i].m;j++)printf("%d:%d ",B[i].n[j],B[i].k[j]);printf("\n");} return 0;}
