// suivre <monde> <trace> <graine> <secondes> <sortie> [largeur] : part du point de reapparition et suit un trajet connu de pres, en gardant
// a chaque instant les meilleures situations (les plus proches du trajet : meme endroit, meme vitesse, meme dash, meduse en main ou non).
// trace : une ligne par image : x y vx vy dashs mode tenue touches   (touches : celles qui menent a l'image suivante)
#include "madeline.h"
#include <time.h>
typedef struct{float x,y,vx,vy;int d,st,ten,k;}Im; static Im C[8000]; static int nc;
typedef struct{Etat s;int parent,j;float e;uint32_t cel;short len;short k[72];bool pris;}Cand;       // une situation en attente
typedef struct{int parent;short len;short*k;}Pas;                                                  // memoire des touches jouees
#define G 4
#define NT 1024
#define ANN 24
static Cand*T[ANN]; static Pas*M; static int nm,capm; static uint64_t gr; static int NBU;
static inline uint64_t R(void){gr^=gr<<13;gr^=gr>>7;gr^=gr<<17;return gr;} static inline int al(int n){return R()%n;}
static double tps(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static const short DIR[9]={0,KR,KL,KU,KD,KR|KU,KL|KU,KR|KD,KL|KD};
int laBoite(void); static int IB=-1; static int8_t COUPS[8000]; /* les coups deja donnes a la boite electrique */
static uint32_t NBOU[8000]; /* les interrupteurs que la trace a deja touches a cette image */
static inline float ecart(const Etat*s,int j){const Im*c=&C[j]; float dx=fabsf(s->x+s->rx-c->x),dy=fabsf(s->y+s->ry-c->y); if(dx>70||dy>60)return 1e6f; float manque=s->porte?0:45.f*__builtin_popcount(NBOU[j]&~s->bou); if(IB>=0&&COUPS[j]>s->b[IB].st)manque+=45.f*(COUPS[j]-s->b[IB].st);
  float e=dx+1.4f*dy; float dv=fabsf(s->vx-c->vx),v=(dv<200?.09f*dv:18+.02f*(dv-200))+.07f*fabsf(s->vy-c->vy); if((s->st==DASH)!=(c->st==DASH)||s->freeze>0)v=fmin(v,8); e+=v+manque;
  if(s->dashes<c->d)e+=45*(c->d-s->dashes); else if(s->dashes>c->d)e-=6; if(s->st!=c->st)e+=(s->st==PLUME||c->st==PLUME||s->st==FRONDE||c->st==FRONDE)?60:6; if((s->tient!=0)!=(c->ten!=0)&&s->st!=PRISE)e+=50; return e;}
static int noter(int parent,const short*k,int n){if(nm==capm){capm=capm?capm*2:65536;M=realloc(M,capm*sizeof(Pas));} M[nm].parent=parent;M[nm].len=n;M[nm].k=malloc(2*n);memcpy(M[nm].k,k,2*n);return nm++;}
static long rejets=0;
static void poser(const Etat*s,int j,int b,float e,int parent,const short*k,int n,int bmin){ // range une situation dans la tranche du trajet ou elle en est
  if(b<=bmin||b>=bmin+ANN||n>72)return; Cand*t=T[b%ANN]; uint32_t c=((int)floorf(s->x/2.f)*73856093u)^((int)floorf(s->y/2.f)*19349663u)^((int)rintf(s->vx/24)*83492791u)^((int)rintf(s->vy/24)*2654435761u)^(s->dashes*31+s->st*7+s->tient*1009+(s->ground?77:0)+(int)s->bou*977+(IB>=0?s->b[IB].st*5003:0)); c^=c>>15;
  uint32_t p=c%NT; for(int i=0;i<4;i++){Cand*x=&t[(p+i)%NT]; if(!x->pris||x->cel==c){if(!x->pris||e<x->e){x->s=*s;x->parent=parent;x->j=j;x->e=e;x->cel=c;x->len=n;memcpy(x->k,k,2*n);x->pris=true;}return;}}
  Cand*w=&t[p]; for(int i=1;i<4;i++)if(t[(p+i)%NT].e>w->e)w=&t[(p+i)%NT]; if(e<w->e){w->s=*s;w->parent=parent;w->j=j;w->e=e;w->cel=c;w->len=n;memcpy(w->k,k,2*n);}else rejets++;}
static float FORCE=1; static int DERN;
static int touches(int j,int L,int prec,short*a){ // les touches du trajet a partir de l'image j, un peu bousculees
  short b[160]; int n=0; for(int t=0;t<L+12;t++)b[t]=j+t<nc?C[j+t].k:(C[nc-1].k&~(PJ|PX|KDM)); int m=L+12;
  int nop=al(100)<18?0:1+al((int)(1+3*FORCE)); for(int o=0;o<nop;o++){ int h=al(100),c=al(L);
    if(h<30){int d=1+al(al(3)?2:5); if(al(2)){memmove(b+c+d,b+c,2*(m-c-d));for(int i=c;i<c+d&&i<m;i++)b[i]=(c?b[c-1]:prec)&~(PJ|PX|KDM);}else{int perdu=0;for(int i=c;i<c+d&&i<m;i++)perdu|=b[i]&(PJ|PX|KDM);memmove(b+c,b+c+d,2*(m-c-d));b[c]|=perdu;}}
    else if(h<52){int e=-1;for(int i=c;i<L;i++)if((b[i]&127)!=((i?b[i-1]:prec)&127)||b[i]&(PJ|PX)){e=i;break;} if(e<0)continue; int d=1+al(3); if(al(2)){for(int i=e;i<e+d&&i<m;i++){int s=b[i];b[i]=(e?b[e-1]:prec)&~(PJ|PX|KDM);if(s&(PJ|PX)&&e+d<m)b[e+d]|=s&(PJ|PX|KDM|KJ|KX);}}else{int s=b[e];for(int i=e-d;i<e;i++)if(i>=0)b[i]=s&~(PJ|PX|KDM);if(e-d>=0){b[e-d]=s;b[e]&=~(PJ|PX);}}}
    else if(h<76){int w=1+al(al(3)?6:16);short d=DIR[al(9)];for(int i=c;i<c+w&&i<m;i++)b[i]=(b[i]&~(KR|KL|KU|KD))|d;}
    else if(h<84){int w=2+al(14);for(int i=c;i<c+w&&i<m;i++)b[i]|=KJ;b[c]|=PJ;}
    else if(h<89){int w=2+al(10);short d=DIR[1+al(8)];for(int i=c;i<c+w&&i<m;i++)b[i]=(b[i]&~(KR|KL|KU|KD))|d|KX;b[c]|=PX|(al(5)?0:KDM);}
    else if(h<95){int w=1+al(12);int q=al(2)?KJ|PJ:KX|PX|KDM;for(int i=c;i<c+w&&i<m;i++)b[i]&=~q;}
    else if(h<97){int d=6+al(26);if(c+d<m){memmove(b+c+d,b+c,2*(m-c-d));short q=(al(2)?DIR[al(3)]:0)|(al(4)?0:KG);for(int i=c;i<c+d&&i<m;i++)b[i]=q;}}      // une pause : se poser, reprendre son souffle
    else{int w=1+al(20);bool on=al(2);for(int i=c;i<c+w&&i<m;i++)b[i]=on?b[i]|KG:b[i]&~KG;}}
  for(n=0;n<L;n++){int k=b[n]; if(k&PJ)k|=KJ; if(k&PX)k|=KX; if((k&KJ)&&!(prec&KJ))k|=PJ; if((k&KX)&&!(prec&KX))k|=PX; if(!(k&PX))k&=~KDM; a[n]=k;prec=k;} return n;}
// --- le tout debut : rejoindre le trajet, comme raccord.c
#define S 9
typedef struct{short n[S],k[S];int m;float cout;int t,cib;}Suite; static Etat E0; static int TM=110,LOIN=200;
static void piece(short*n,short*k){int h=al(10);short d=DIR[al(3)==0?al(9):al(3)]; if(h<3){*n=1+al(24);*k=d;}else if(h<6){*n=1+al(18);*k=d|KJ;}else if(h<9){*n=2+al(16);*k=DIR[al(9)]|KX|(al(7)?0:KDM);}else{*n=1+al(14);*k=d|KG;}}
static int derouler(const Suite*q,short*a){int t=0,av=0;for(int i=0;i<q->m;i++)for(int j=0;j<q->n[i]&&t<TM;j++){int k=q->k[i],kk=k&~KDM;if((k&KX)&&!(av&KX))kk|=PX|(k&KDM);if((k&KJ)&&!(av&KJ))kk|=PJ;av=k;a[t++]=kk;}return t;}
static void juger(Suite*q,Etat*g){q->cout=1e9f;Etat s=E0;short a[256];int n=derouler(q,a);for(int t=0;t<n;t++){pas(&s,a[t]);if(s.dead||s.won)return;if(s.freeze>0)continue;for(int c=0;c<LOIN&&c<nc;c++){if(fabsf(s.x-C[c].x)>40)continue;float e=ecart(&s,c)+t*.01f;if(e<q->cout){q->cout=e;q->t=t+1;q->cib=c;if(g)*g=s;}}}}
static int *best,nbest; static float qual=-1;
static int chemin(int id,const short*k,int n,int*o){int p[4000],m=0;for(int a=id;a>=0;a=M[a].parent)p[m++]=a;int t=0;while(m--)for(int i=0;i<M[p[m]].len;i++)o[t++]=M[p[m]].k[i];for(int i=0;i<n;i++)o[t++]=k[i];return t;}
static int jouer(const int*q,int n){Etat s;naitre(&s);for(int i=0;i<n;i++){pas(&s,q[i]);if(s.won)return i+1;if(s.dead)return -i-1;}return 0;}
static float solide(const int*q,int n,int e){int b=0;static int V[8000];for(int z=0;z<e;z++){int m=0;CDB=al(5)-2;for(int i=0;i<n;){int j=i+1;while(j<n&&q[j]==(q[i]&~(PJ|PX|KDM)))j++;int r=al(100),f=j+(r<5?-1:r<10?1:0);if(f<=m)f=m+1;for(int c=0;m<f&&m<7990;c++)V[m++]=c?q[i]&~(PJ|PX|KDM):q[i];i=j;}if(jouer(V,m)>0)b++;}CDB=0;return (float)b/e;}
int main(int na,char**v){charger(v[1]);FILE*F=fopen(v[2],"r");while(nc<7990&&fscanf(F,"%f%f%f%f%d%d%d%d",&C[nc].x,&C[nc].y,&C[nc].vx,&C[nc].vy,&C[nc].d,&C[nc].st,&C[nc].ten,&C[nc].k)==8)nc++;fclose(F); IB=laBoite(); if(IB>=0){float bx=0,by=0;for(int i=0;i<nent;i++)if(ent[i].t==E_BOITE){bx=ent[i].x+16;by=ent[i].y+16;} int n=0; for(int j=1;j<nc;j++){const Im*a=&C[j-1],*c=&C[j]; if(n<2&&a->st==DASH&&c->st!=DASH&&fabsf(c->vy+120)<2&&(fabsf(fabsf(c->vx)-120)<3||fabsf(c->vx)<1)&&fabsf(c->x-bx)<44&&fabsf(c->y-6-by)<40)n++; COUPS[j]=n;} fprintf(stderr,"coups sur la boite dans la trace : %d\n",n);} {uint32_t vu=0;for(int j=0;j<nc;j++){for(int i=0;i<nent;i++)if(ent[i].t==E_BOUTON){int b=(int)ent[i].c;if(b>=32||(vu>>b&1))continue;if(C[j].x+4>ent[i].x-9&&C[j].x-4<ent[i].x+9&&C[j].y>ent[i].y-9&&C[j].y-11<ent[i].y+9)vu|=1u<<b;}NBOU[j]=vu;}if(vu)fprintf(stderr,"interrupteurs touches par la trace : %d\n",__builtin_popcount(vu));}
  gr=88172645463325252ull*(2*atoi(v[3])+1);for(int i=0;i<20;i++)R(); double lim=atof(v[4]),t0=tps(); int LARG=na>6?atoi(v[6]):360; best=malloc(4*8000); naitre(&E0); for(int i=0;i<ANN;i++)T[i]=malloc(sizeof(Cand)*NT); NBU=nc/G+1;
  static Suite DB[600]; int ndb=0; double tr=fmin(lim*.3,14); // raccords possibles
  while(tps()-t0<tr){Suite q={.m=2+al(4)};for(int i=0;i<q.m;i++)piece(&q.n[i],&q.k[i]);juger(&q,NULL);if(q.cout>1e5f)continue; float te=8;int rien=0;Suite m=q;
    for(int it=0;it<3000&&rien<900;it++,te*=.997f){Suite p=q;int h=al(12),i=al(p.m); if(h<5)p.n[i]=p.n[i]+(al(2)?1:-1)*(1+al(al(3)?2:8));else if(h<7)p.k[i]=(p.k[i]&(KX|KJ|KG|KDM))|DIR[al(9)];else if(h<8)piece(&p.n[i],&p.k[i]);else if(h<9&&p.m<S){for(int j=p.m;j>i;j--){p.n[j]=p.n[j-1];p.k[j]=p.k[j-1];}p.m++;piece(&p.n[i],&p.k[i]);}else if(h<10&&p.m>1){for(int j=i;j<p.m-1;j++){p.n[j]=p.n[j+1];p.k[j]=p.k[j+1];}p.m--;}
      if(p.n[i]<1)p.n[i]=1;juger(&p,NULL);if(p.cout<q.cout||(p.cout<1e5f&&(R()&0xffff)/65536.f<expf((q.cout-p.cout)/te))){q=p;if(ndb<600&&al(30)==0&&q.cout<30)DB[ndb++]=q;}if(q.cout<m.cout-.001f){m=q;rien=0;}else rien++;}
    if(ndb<600)DB[ndb++]=m;else{int w=0;for(int i=1;i<600;i++)if(DB[i].cout>DB[w].cout)w=i;if(m.cout<DB[w].cout)DB[w]=m;}}
  float mr=1e9;for(int i=0;i<ndb;i++)if(DB[i].cout<mr)mr=DB[i].cout;
  int gagnes=0,loin=0,passes=0; long images=0; float LARGF=LARG; static int ordre[NT];
  while(tps()-t0<lim&&qual<.9f&&ndb){ passes++; int gp=gagnes; for(int i=0;i<ANN;i++)for(int j=0;j<NT;j++)T[i][j].pris=false; for(int i=0;i<nm;i++)free(M[i].k);nm=0; FORCE=(float[]){.7f,1.f,1.6f}[passes%3]; int bmort=0;
    static short LA[600][256]; int trait[600]; for(int i=0;i<ndb;i++)trait[i]=0; (void)LA;
    for(int b=0;b<NBU+ANN&&tps()-t0<lim&&gagnes-gp<150;b++){ Cand*t=T[b%ANN];
      // les raccords qui arrivent bientot ici
      for(int i=0;i<ndb;i++)if(!trait[i]&&DB[i].cib/G<=b+2){trait[i]=1;Etat s;Suite q=DB[i];juger(&q,&s);short a[256];int n=derouler(&q,a);n=q.t<n?q.t:n;if(n>250||q.cout>60)continue;int id=noter(-1,a,n);Etat z=s; // on le pose comme point de depart, sans touche de plus
          int bb=q.cib/G;if(bb<=b-1)bb=b;Cand*u=T[(bb)%ANN];int w=al(NT);for(int y=0;y<6&&u[w].pris;y++)w=al(NT);if(!u[w].pris||u[w].e>q.cout){u[w].s=z;u[w].parent=id;u[w].j=q.cib;u[w].e=q.cout;u[w].cel=(uint32_t)R();u[w].len=0;u[w].pris=true;}}
      int n=0;for(int i=0;i<NT;i++)if(t[i].pris)ordre[n++]=i; if(!n){if(++bmort>ANN&&b>60)break;continue;} bmort=0; if(b*G>loin)loin=b*G;
      for(int i=1;i<n;i++){int x=ordre[i],j=i;while(j>0&&t[ordre[j-1]].e>t[x].e){ordre[j]=ordre[j-1];j--;}ordre[j]=x;} if(getenv("VOIR")){const Cand*z=&t[ordre[0]];for(int i=0;i<n;i++)if(t[ordre[i]].s.dashes>=C[t[ordre[i]].j].d){z=&t[ordre[i]];fprintf(stderr,"* ");break;}const Im*c=&C[z->j];fprintf(stderr,"%d j%d n%d e%.1f | %.0f %.0f v %.0f %.0f d%d st%d t%d sta%.0f | trace %.0f %.0f v %.0f %.0f d%d st%d t%d\n",b,z->j,n,z->e,(float)z->s.x,(float)z->s.y,z->s.vx,z->s.vy,z->s.dashes,z->s.st,z->s.tient,z->s.sta,c->x,c->y,c->vx,c->vy,c->d,c->st,c->ten);} if(n>LARGF){static int o2[NT];int m=0,q1=(int)(LARGF*.55f),na=0;for(int p=0;p<2;p++)for(int i=0;i<n&&(p?m<(int)LARGF:na<q1);i++){const Cand*z=&t[ordre[i]];bool bien=z->s.dashes>=C[z->j].d&&(z->s.tient!=0)==(C[z->j].ten!=0);if(p==0&&bien){o2[m++]=ordre[i];na++;}else if(p==1){bool deja=false;for(int y=0;y<na&&!deja;y++)deja=o2[y]==ordre[i];if(!deja)o2[m++]=ordre[i];}}n=m;memcpy(ordre,o2,4*n);}
      int tot=passes<3?4000:passes<6?8000:14000; static int ID[NT]; for(int i=0;i<n;i++)ID[i]=t[ordre[i]].len?noter(t[ordre[i]].parent,t[ordre[i]].k,t[ordre[i]].len):t[ordre[i]].parent;
      for(int r=0;r<tot;r++){int i=al(3)?al(n):al(1+n/4);Cand*c=&t[ordre[i]];int L=(int[]){6,10,16,24,36,56}[al(6)]+al(6);short a[80];int prec=c->len?c->k[c->len-1]:(ID[i]>=0?M[ID[i]].k[M[ID[i]].len-1]:0);L=touches(c->j,L,prec,a);Etat s=c->s;int f=0;
        for(;f<L;f++){pas(&s,a[f]);images++;if(s.dead)break;if(s.won){f++;break;}
          if((f>=5&&f%6==5)||f==L-1){int jj=-1;float me=1e5;bool rech=s.dashes>c->s.dashes&&s.ground;int j0=rech?c->j-16:c->j+(f+1)/3-2,j1=c->j+(f+1)*3/2+8;for(int j=j0<0?0:j0;j<=j1&&j<nc;j++){float e=ecart(&s,j)+.15f*fabsf((float)(j-c->j-f-1));if(e<me){me=e;jj=j;}}if((jj>c->j||(rech&&jj>=0))&&me<75){int bb=jj/G;if(rech&&bb<=b)bb=b+1;poser(&s,jj,bb,me+.12f*c->e,ID[i],a,f+1,b);}else if(me>120)break;}}
        if(s.won){static int q[8000];int l=chemin(ID[i],a,f,q);int g=jouer(q,l);if(g>0){gagnes++;float so=solide(q,g,40);if(so>qual)so=solide(q,g,200);if(so>qual){qual=so;nbest=g;memcpy(best,q,4*g);}}loin=nc;}}
      for(int i=0;i<NT;i++)t[i].pris=false; }
    if(passes%3==0&&LARGF<NT*.9f)LARGF*=1.5f;}
  if(nbest){F=fopen(v[5],"w");for(int i=0;i<nbest;i++)fprintf(F,"%d ",best[i]);fclose(F);}
  printf("%s %d images, solidite %.2f, %d gagnants, raccord %.1f (%d), loin %d/%d, %d passes, %.1f M images en %.0f s\n",nbest?"GAGNE":"RATE",nbest,qual,gagnes,mr,ndb,loin,nc,passes,images/1e6,tps()-t0);return 0;}
