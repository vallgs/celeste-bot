// madeline.c : voir madeline.h. Ecrit d'apres le comportement du jeu (images de 1/60 s, positions au pixel, vitesses en pixels/s).
#include "madeline.h"
static void rebondF(Etat*s,float y); static inline float poX(const Pois*p,const Ent*e); static inline float poY(const Pois*p,const Ent*e); static void poissonExplose(Etat*s,Pois*p,bool contact);
#undef DT
static const float DT0=0.0166667f; static float DT=0.0166667f;      // la duree d'une image : plus courte quand Oshiro la frole (ralenti)
int gx,gy,gw,gh; uint8_t grille[MAXG][MAXG]; Ent ent[1500]; int nent; int RX,RY,RW,RH,TX,TY,TW,TH; int maxdash=1,norefill=0; float SX,SY; int COLD0; static int TENIR=0,INTERM=0; /* INTERM : etape au milieu d'une salle, en sortir n'est pas gagner */ /* sortir avec la meduse en main */
#define GAGNE(s) do{if(TENIR&&!(s)->tient)tuer(s);else (s)->won=true;}while(0)
 static int nv,vo[32][4];
static int nb,ibl[MB],ilave=-1; 
static inline float app(float v,float t,float d){return v>t? (v-d<t?t:v-d):(v+d>t?t:v+d);}
static inline int sgn(float v){return v>0?1:v<0?-1:0;}
static inline float fmn(float a,float b){return a<b?a:b;} static inline float fmx(float a,float b){return a>b?a:b;}
// boite de Madeline : gauche x-4, droite x+4, haut y-11 (ou -6 accroupie), bas y
static inline int hautde(const Etat*s){return s->hb?10:s->duck?6:11;}
static inline int basde(const Etat*s){return s->hb?2:0;}   // la forme de Madeline en plume : 8x8, un peu plus haut
static inline bool rec(float l,float t,float r,float b,float x,float y,float w,float h){return l<x+w&&r>x&&t<y+h&&b>y;}
static inline bool tuiles(int l,int t,int r,int b){
  int c0=(l-gx)>>3,c1=(r-1-gx)>>3,r0=(t-gy)>>3,r1=(b-1-gy)>>3; if(c0<0)c0=0; if(r0<0)r0=0; if(c1>=gw)c1=gw-1; if(r1>=gh)r1=gh-1;
  for(int j=r0;j<=r1;j++)for(int i=c0;i<=c1;i++)if(grille[j][i])return true; return false;}
static int CN,CA0,CF0; static float CTE=1; int CATT;      // Farewell : 2 a 4 couleurs, la couleur allumee au depart, l'image du premier changement, la vitesse de la musique, l'attente avant de partir
static int cassette(int t,int a,int*dy){ // blocs-cassette : 80 images presents, 80 images absents ; ils s'enfoncent d'un pixel juste avant de disparaitre
  if(CN){bool on=t>>a&1;*dy=(t>>(4+a)&1)?1:on?0:2;return on;}      // Farewell : t = couleur allumee + couleurs qui vont changer
  int p=(t+320-(a?100:20))%160; bool on=p<80; *dy=on?(p>=70?1:0):(p>=150?1:2); return on;}
static _Thread_local bool SANSREVE; static int npl,ipl[4];
static int nriv; static int nbou; static short ibo[32]; static int nmo; static short imo[8]; static bool aCass,espace; static int CAMY;   // dans l'espace, l'ecran boucle : sortie par le bas, retour par le haut
 static int nsol,isol[400],njt,ijt[64];
static int nlu; static float luPh[MLU]; static _Thread_local int LUG=-1,LUH=-1,LUX,LUY; static _Thread_local uint8_t LUF[1500];     // blocs de lune : ils se balancent, s'enfoncent sous son poids et reculent sous un dash
static inline void luD(const Etat*s,int g,int i,int*X,int*Y){if(g==LUG&&!LUF[i]){*X=LUX;*Y=LUY;}else{*X=s->lu[g].ox;*Y=s->lu[g].oy;}}
#define NCS 512
static short scol[NCS][100]; static int nscol[NCS]; static short lum[MLU][120]; static int nlum[MLU]; static float lub[MLU][4];   // murs-objets par colonnes de 16 px ; membres et cadre de chaque groupe de blocs de lune
static uint8_t obg[MAXG][MAXG]; static bool obT;   // cases de 8 px ou un mur-objet peut se trouver : ailleurs, inutile de les relire un par un
static inline int obLa(int l,int t,int r,int b){if(obT)return 1; int v=0; int c0=(l-gx)>>3,c1=(r-1-gx)>>3,r0=(t-gy)>>3,r1=(b-1-gy)>>3; if(c0<0||r0<0||c1>=gw||r1>=gh)return 1;
  for(int j=r0;j<=r1;j++)for(int i=c0;i<=c1;i++)v|=obg[j][i]; return v;}   // 2 : la case est pleine, mur garanti
static int nrv; static short irv[8]; static float RVT[268];      // les blocs de reve qui font l'aller-retour (80 pixels en 134 images, en douceur)
static inline void revD(const Etat*s,const Ent*e,float*X,float*Y){float f=RVT[s->rvk%268];*X=rintf((e->nx[0]-e->x)*f);*Y=rintf((e->ny[0]-e->y)*f);}
static bool solide_boite(const Etat*s,int l,int t,int r,int b,int*qui){      // qui : -1 mur, sinon numero du bloc
  if(tuiles(l,t,r,b)){if(qui)*qui=-1;return true;}
  for(int i=0;i<nb;i++){const Bloc*B=&s->b[i]; const Ent*e=&ent[ibl[i]]; if(B->col&&rec(l,t,r,b,B->x,B->y,e->w,e->h)){if(qui)*qui=i;return true;}}
  int ob=nsol?obLa(l,t,r,b):0; if(ob&2&&!qui)return true;
  if(!ob)return false; int c0=(l-gx)>>4,c1=(r-1-gx)>>4,trouve=-1; bool tout=obT||c0<0||c1>=NCS; if(tout)c0=c1=0;
  for(int c=c0;c<=c1;c++)for(int z=0,n=tout?nsol:nscol[c];z<n;z++){int i=tout?z:scol[c][z]; if(trouve>=0&&i>=trouve)break; const Ent*e=&ent[isol[i]]; float X=e->x,Y=e->y,W=e->w,H=e->h; if(e->t==E_ICE){if(!s->cold)continue;X+=2;Y+=3;W-=4;H-=5;} else if(e->t==E_BARRIER){if(s->cold)continue;X+=2;Y+=3;W-=4;H-=5;} else if(e->t==E_DASHBLOC&&(s->casse>>(63-i)&1))continue; else if(e->t==E_REVE&&SANSREVE)continue; else if(e->t==E_REVE&&e->n){float a,b_;revD(s,e,&a,&b_);X+=a;Y+=b_;} else if(e->t==E_LUNE){if(isol[i]==LUH)continue;int ox,oy;luD(s,(int)e->a,isol[i],&ox,&oy);X+=ox;Y+=oy;} else if(e->t==E_CASS){int dy;if(!cassette(s->cas,(int)e->a,&dy))continue;Y+=dy;H-=dy;}
    else if(e->t==E_SOLID&&e->b==-9){int q=(int)e->c-100;if(s->rub[q/32]>2+4*(q%32))continue;}   // mur fissure deja tombe
    else if(e->t==E_SOLID&&e->b<0){if(s->miS[(int)e->c]==3||s->miS[(int)e->c]==5)continue;}   // bloc qui s'effrite
    else if(e->t==E_SOLID&&e->b>0&&s->porte>45){float u=fmn(1,(s->porte-45)/120.f);u=1-u;Y+=rintf(e->c*(1-u*u*u));if(e->n)X+=rintf(e->nx[0]*(1-u*u*u));}   // grille : 0,7 s apres le bouton elle glisse pendant 2 s
    if(rec(l,t,r,b,X,Y,W,H)){if(!qui)return true; trouve=i;break;}}
  if(trouve>=0){*qui=-2-trouve;return true;} return false;}
static inline bool sol(const Etat*s,int dx,int dy){int h=hautde(s);return solide_boite(s,s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy-basde(s),NULL);}
static inline bool solq(const Etat*s,int dx,int dy,int*q){int h=hautde(s);return solide_boite(s,s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy-basde(s),q);}
static inline bool jtrec(const Etat*s,const Ent*e,int l,int t,int r,int b){int X=e->x,Y=e->y; if(e->a>0){const Plat*p=&s->p[(int)e->a-1]; if(p->off)return false; X=p->x;Y=p->y;} else if(e->b<0){int i=(int)(e-ent),ox,oy;if(i==LUH)return false;luD(s,(int)-e->b-1,i,&ox,&oy);X+=ox;Y+=oy;} return rec(l,t,r,b,X,Y,e->w,5);}
static bool jt_dehors(const Etat*s,int dy){ // plateforme traversable touchee a y+dy mais pas a y
  int h=hautde(s); for(int i=0;i<njt;i++){const Ent*e=&ent[ijt[i]]; if(jtrec(s,e,s->x-4,s->y+dy-h,s->x+4,s->y+dy-basde(s))&&!jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-basde(s)))return true;} return false;}
static bool jt_dedans(const Etat*s){int h=hautde(s);for(int i=0;i<njt;i++){const Ent*e=&ent[ijt[i]]; if(jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-basde(s)))return true;}return false;}
static inline bool posee(const Etat*s,int dx){Etat*q=(Etat*)s; int x=s->x; q->x+=dx; bool r=sol(q,0,1)||jt_dehors(q,1); q->x=x; return r;}
static bool peut_debout(const Etat*s){if(!s->duck)return true; return !solide_boite(s,s->x-4,s->y-11,s->x+4,s->y-basde(s),NULL);}
static bool bornes(const Etat*s,int d){return s->x-4+d*2>=RX&&s->x+4+d*2<RX+RW;}
static bool boosteur(const Etat*s,int d,bool glace,int dx,int dy){ // mur roulant (feu) ou mur de glace, contre elle du cote d
  int h=hautde(s); for(int i=0;i<nent;i++)if(ent[i].t==E_BOOSTER){Ent*e=&ent[i]; if((s->cold!=0||e->b>0)!=glace)continue; int l=e->a>0; /* a=1 : pose sur le mur de gauche */
    float X=l?e->x:e->x+6; if(rec(s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy-basde(s),X,e->y,2,e->h)&&(l?-1:1)==d)return true;} return false;}
static bool grimpe(const Etat*s,int d,int dy){return bornes(s,d)&&!boosteur(s,s->face,true,2*s->face,dy)&&sol(s,d*2,dy);}
static bool grimpe2(const Etat*s,int d){return bornes(s,d)&&!boosteur(s,d,true,2*d,0)&&sol(s,d*2,0);}
static bool coupe(const Etat*s);
static bool dashAtk(const Etat*s){return s->atk>0||s->st==ROUGE;}
static bool pics_contre(const Etat*s,int d){for(int i=0;i<nent;i++){Ent*e=&ent[i]; if(e->t==(d>0?E_SPIKE_L:E_SPIKE_R)){float X=d>0?e->x-3:e->x; if(rec(s->x+d*5-4,s->y-hautde(s),s->x+d*5+4,s->y,X,e->y,3,e->h))return true;}}return false;}
static bool murSaut(const Etat*s,int d){int n=3; if(dashAtk(s)&&s->ddx==0&&s->ddy==-1&&!pics_contre(s,d))n=5; return bornes(s,d)&&sol(s,d*n,0);}   // la glace empeche de s'accrocher, pas de sauter contre elle
static void lift(const Etat*s,float*X,float*Y){float a=s->lcx,b=s->lcy; if(a==0&&b==0){a=s->llx;b=s->lly;} if(fabsf(a)>250)a=250*sgn(a); if(b>0)b=0; else if(b<-130)b=-130; *X=a;*Y=b;}
static void metlift(Etat*s,float a,float b){s->lcx=a;s->lcy=b; if(a!=0||b!=0){s->llx=a;s->lly=b;s->liftT=.16f;}}
static void ajlift(Etat*s){float a,b;lift(s,&a,&b);s->vx+=a;s->vy+=b;}
static void tuer(Etat*s);static bool neigeTouche(Etat*s);static void collH(Etat*s,int q); static void collV(Etat*s,int q);
static bool bougeHE(Etat*s,int n,bool cb){int d=sgn(n);while(n){int q;if(solq(s,d,0,&q)){s->rx=0;if(cb)collH(s,q);return true;}s->x+=d;n-=d;}return false;}
static bool bougeVE(Etat*s,int n,bool cb){int d=sgn(n);while(n){int q;if(solq(s,0,d,&q)||(d>0&&(q=-1,jt_dehors(s,1)))){s->ry=0;if(cb)collV(s,q);return true;}s->y+=d;n-=d;}return false;}
static void bougeH(Etat*s,float v,bool cb){s->rx+=v;int n=(int)rintf(s->rx);if(n){s->rx-=n;bougeHE(s,n,cb);}}
static void bougeV(Etat*s,float v,bool cb){s->ry+=v;int n=(int)rintf(s->ry);if(n){s->ry-=n;bougeVE(s,n,cb);}}
static void changer(Etat*s,int st);
static int portes_[1500];   // 1 + numero du bloc rebondissant sur lequel ces pics sont fixes
static inline bool suit(const Etat*s,int i,float*dx,float*dy){int p=portes_[i]; *dx=*dy=0; if(!p)return true; if(p>=6000){revD(s,&ent[p-6000],dx,dy);return true;} if(p>=4000){*dx=s->lu[p-4000].ox;*dy=s->lu[p-4000].oy;return true;} if(p>=2000){if(s->porte>45){const Ent*G=&ent[p-2000];float u=1-fmn(1,(s->porte-45)/120.f),f=1-u*u*u;*dx=rintf(G->nx[0]*f);*dy=rintf(G->c*f);}return true;} if(p<0){int q;bool on=cassette(s->cas,(int)ent[-p-1].a,&q);*dy=q;return on;} const Bloc*B=&s->b[p-1]; *dx=B->x-ent[ibl[p-1]].x;*dy=B->y-ent[ibl[p-1]].y; return B->col;}
void poussiere(const Etat*s,const Ent*e,float*X,float*Y){   // a=0,1,2 : aller-retour lent, normal, rapide ; a=3,4 : elle tourne
  static const float PA[3]={.3f,.2f,.6f},MO[3]={.9f,.4f,.3f}; int v=(int)e->a; float T=s->onde+e->c-s->retard; const float D0=0.0166667f;
  if(v>=3){float dx=e->x-e->nx[0],dy=e->y-e->ny[0],R=sqrtf(dx*dx+dy*dy),an=atan2f(dy,dx)+(v==4?1:-1)*T*D0/1.8f*6.2831853f; *X=e->nx[0]+R*cosf(an);*Y=e->ny[0]+R*sinf(an);return;}
  int na=(int)ceilf(MO[v]/D0-.001f),np=(int)ceilf(PA[v]/D0-.001f),P=na+np; float z=fmodf(T,2*P); if(z<0)z+=2*P; float u=z<P?fmn(1,z*D0/MO[v]):1-fmn(1,(z-P)*D0/MO[v]),E=.5f-.5f*cosf(3.14159265f*u);
  *X=e->x+(e->nx[0]-e->x)*E;*Y=e->y+(e->ny[0]-e->y)*E;}
static inline bool cercle(float cx,float cy,float r,float l,float t,float rr,float b);
static bool PLEIN=false;      // l'aide au passage des plateformes regarde le corps entier, pas la partie fragile
static int inr[1500];
static bool pics_dash(const Etat*s,int dx,int dy){ // DashCorrectCheck : ne pas se faire glisser sur des pics
  int h=hautde(s); for(int i=0;i<nent;i++){Ent*e=&ent[i]; if(e->t==E_SPINNER){int l=s->x+dx-4,r=s->x+dx+4,t=s->y+dy-h,b=s->y+dy-(PLEIN?0:s->hb?3:2);float DX,DY;if(fabsf(e->x-s->x)<200&&suit(s,i,&DX,&DY)&&(cercle(e->x+DX,e->y+DY,6,l,t,r,b)||rec(l,t,r,b,e->x+DX-8,e->y+DY-3,16,4)))return true;continue;}
    if(e->t==E_PIQ&&e->a==0){int q=inr[i],N=(int)(e->w/4); float DX,DY; if(q<MQ&&s->qi[q]&&s->temps-s->qt[q]>=28&&suit(s,i,&DX,&DY)&&rec(s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy,e->x+DX,e->y+DY-4,e->w,4)){int g=(int)((s->x+dx-4-e->x-DX)/4),c=(int)((s->x+dx+4-e->x-DX)/4),lo=s->qan[q]&&s->qlo[q]<s->qvl[q]?s->qlo[q]:s->qvl[q],hi=s->qan[q]&&s->qhi[q]>s->qvh[q]?s->qhi[q]:s->qvh[q]; if(c>=0&&g<N&&c>=lo&&g<=hi)return true;} continue;}      // les pics qui sortent apres coup : une fois dehors, ils bloquent le rebord
    if(e->t>E_SPIKE_R)continue; float DX,DY; if(!suit(s,i,&DX,&DY))continue; float X=e->x+DX,Y=e->y+DY,W=3,H=3; if(e->t==E_SPIKE_U){Y-=3;W=e->w;}else if(e->t==E_SPIKE_D){W=e->w;}else if(e->t==E_SPIKE_L){X-=3;H=e->h;}else if(e->t==E_SPIKE_R){H=e->h;}else continue;
    if(rec(s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy-(PLEIN?0:s->hb?3:2),X,Y,W,H))return true;} return false;}
static bool ailee,envol;      // envol : on a le droit de dasher si la fraise est attrapee dans la demi-seconde, avant qu'elle parte
static float monteeF(int f){float t=(f-1)/60.f,u=t<.25f?1-t/.25f:0,y=12.5f*(1-u*u*u*u); if(t>.3f)y+=200*(t-.3f)*(t-.3f); return y;}
//      // fraise ailee : un dash la fait fuir, donc aucun dash avant de l'avoir prise (les bulles, elles, ne comptent pas)
static bool sol_sur(const Etat*s);
static bool champ(int l,int t,int r,int b){for(int i=0;i<nent;i++){const Ent*e=&ent[i]; if(e->t==E_CHAMP&&rec(l,t,r,b,e->x,e->y,e->w,e->h))return true; if(e->t==E_PIQ&&e->a!=1&&rec(l,t,r,b+2,e->a==2?e->x-4:e->x,e->a==0?e->y-4:e->y,e->a==0?e->w:4,e->a==0?4:e->h))return true;} return false;}   // la, une fraise ne se valide pas
static bool dans_pics(const Etat*s){ // posee en frolant des pics : le dash ne se recharge pas
  int h=hautde(s); for(int i=0;i<nent;i++){const Ent*e=&ent[i]; if(e->t>E_SPIKE_R)continue; float DX,DY; if(!suit(s,i,&DX,&DY))continue; float X=e->x+DX,Y=e->y+DY,W=3,H=3; if(e->t==E_SPIKE_U){Y-=3;W=e->w;}else if(e->t==E_SPIKE_D){W=e->w;}else if(e->t==E_SPIKE_L){X-=3;H=e->h;}else H=e->h;
    if(rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),X,Y,W,H))return true;} return false;}
static bool frappe(Etat*s,int i,int dx,int dy){   // un dash dans Kevin : il fonce vers elle, elle rebondit
  Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; int cx=-dx,cy=-dy; if((B->st!=0&&!s->kpret)||(s->kcx==cx&&s->kcy==cy))return false; if((cx&&e->a==2)||(cy&&e->a==1))return false;
  s->kcx=cx;s->kcy=cy;s->kpret=false;B->st=1;B->tm=.41f;B->mx=B->my=0; int n=s->kn; if(!(n>0&&((s->kdx[n-1]==cx&&s->kdy[n-1]==cy)||(s->kdx[n-1]==-cx&&s->kdy[n-1]==-cy)))&&n<5){s->kx[n]=B->x;s->ky[n]=B->y;s->kdx[n]=cx;s->kdy[n]=cy;s->kn++;}
  s->vx=-dx*120;s->vy=-120;s->varV=-120;s->varT=.15f;s->autoJump=true;s->autoT=0;s->atk=0;s->slideT=1.2f;s->boostT=0;s->launched=false;s->forceT=0;if(s->st!=NORMAL)changer(s,NORMAL);return true;}
static bool frappeBoite(Etat*s,int i,int dx,int dy){   // la boite electrique de Farewell : le 1er dash la fait reculer, le 2e la casse, coupe tous les eclairs et rend le dash
  Bloc*B=&s->b[i]; B->dx=dx;B->dy=dy; if(B->st==0){B->st=1;B->wind=1;s->freeze=6;}else{B->st=2;B->col=false;s->freeze=12;if(s->dashes<maxdash)s->dashes=maxdash;}
  s->vx=-dx*120;s->vy=-120;s->varV=-120;s->varT=.15f;s->autoJump=true;s->autoT=0;s->atk=0;s->slideT=1.2f;s->boostT=0;s->launched=false;s->forceT=0;if(s->st!=NORMAL)changer(s,NORMAL);return true;}
static bool monte_jt(const Etat*s,const Ent*e);
static bool brise(Etat*s,int q,int d){ if(q==-1&&!d&&dashAtk(s)&&s->vy>0)for(int i=0;i<nent;i++)if(ent[i].t==E_JT&&ent[i].b<=-1&&monte_jt(s,&ent[i])){Lune*L=&s->lu[(int)(-1-ent[i].b)];if(L->dE<=.2f){L->dE=1;L->dx=0;L->dy=1;}break;}      // une plateforme fine accrochee a un bloc de lune : le dash l'enfonce aussi
  if(q>=0&&ent[ibl[q]].t==E_BOITE&&dashAtk(s))return frappeBoite(s,q,-d,d?0:sgn(s->vy));
  if(q<=-2&&ent[isol[-2-q]].t==E_LUNE){Lune*L=&s->lu[(int)ent[isol[-2-q]].a];if((s->st==ROUGE||dashAtk(s))&&L->dE<=.2f){L->dE=1;L->dx=-d;L->dy=d?0:sgn(s->vy);}return false;} if(q>=0&&ent[ibl[q]].t==E_KEVIN&&dashAtk(s))return frappe(s,q,-d,d?0:sgn(s->vy));
  if(q<=-2&&ent[isol[-2-q]].t==E_SOLID&&((ent[isol[-2-q]].b==-2&&!d&&s->vy<0)||(ent[isol[-2-q]].b==-4&&!d&&s->vy>0)||(ent[isol[-2-q]].b==-5&&d<0)||(ent[isol[-2-q]].b==-6&&d>0))&&dashAtk(s)){int c=(int)ent[isol[-2-q]].c;s->miS[c]=5;s->miS[c+1]=4;s->miT[c+1]=0;return s->st==ROUGE;}   // interrupteur (plafond, sol, droite, gauche) : sa grille s'ouvre
  if(q<=-2&&ent[isol[-2-q]].t==E_SOLID&&ent[isol[-2-q]].a>0&&(s->st==DASH||dashAtk(s))){tuer(s);return true;}   // bloc de reve, Kevin : jamais en dash // un dash dans un bloc fragile : il casse et la renvoie
  if(q>-2||!dashAtk(s)||ent[isol[-2-q]].t!=E_DASHBLOC)return false; s->casse|=1ull<<(63-(-2-q));
  s->vx=d*120;s->vy=-120;s->varV=-120;s->varT=.15f;s->autoJump=true;s->autoT=0;s->atk=0;s->slideT=1.2f;s->boostT=0;s->launched=false;s->forceT=0;s->gelR=1;if(s->st!=NORMAL)changer(s,NORMAL);return true;}
static bool touche(const Etat*s,int dx,int dy,bool reve){int h=hautde(s),l=s->x+dx-4,t=s->y+dy-h,r=s->x+dx+4,b=s->y+dy-basde(s); if(reve){for(int i=0;i<nsol;i++){const Ent*e=&ent[isol[i]]; if(e->t!=E_REVE)continue; float a=0,b_=0;if(e->n)revD(s,e,&a,&b_); if(rec(l,t,r,b,e->x+a,e->y+b_,e->w,e->h))return true;} return false;}
  SANSREVE=true; bool z=solide_boite(s,l,t,r,b,NULL); SANSREVE=false; return z;}
static bool entre_reve(Etat*s,int dx,int dy){   // un dash dans un bloc de reve
  if(!dashAtk(s)||!((dx==sgn(s->ddx))||(dy==sgn(s->ddy)))||!touche(s,dx,dy,true))return false;
  if(touche(s,dx,dy,false)){float v=dx?s->vy:s->vx; int ax=dy?1:0,ay=dx?1:0; bool ok=false;
    if(v<=0)for(int n=-1;n>=-4&&!ok;n--)if(!touche(s,dx+ax*n,dy+ay*n,false)){s->x+=ax*n;s->y+=ay*n;ok=true;}
    if(!ok&&v>=0)for(int n=1;n<=4&&!ok;n++)if(!touche(s,dx+ax*n,dy+ay*n,false)){s->x+=ax*n;s->y+=ay*n;ok=true;} if(!ok)return false;}
  changer(s,REVE);s->atk=0;return true;}
static void collH(Etat*s,int q){ if(s->st==REVE)return;
  if(s->st==PLUME){if(s->volT<.2f)s->vx=0;else s->vx*=-.5f;return;}
  if(sgn(s->vx)==sgn(s->ddx)&&s->ddx!=0&&brise(s,q,-sgn(s->vx)))return;
  if(s->st==DASH||s->st==ROUGE){ int d=sgn(s->vx);
    if(s->ground){bool du=s->duck;s->duck=true;bool ok=!sol(s,d,0);s->duck=du; if(ok){s->duck=true;return;}}
    else if(s->vy==0&&s->vx!=0){for(int i=1;i<=4;i++)for(int j=1;j>=-1;j-=2)if(!sol(s,d,i*j)&&sol(s,d,i*j-j)&&!pics_dash(s,d,i*j)){bougeVE(s,i*j,false);bougeHE(s,d,false);return;}}}
  if(s->vx!=0&&entre_reve(s,sgn(s->vx),0))return;
  if(s->retT<=0){s->retV=s->vx;s->retT=.06f;}
  s->vx=0;s->atk=0;if(s->st==ROUGE)changer(s,ECRASE);}
static void collV(Etat*s,int q){ if(s->st==REVE)return;
  if(s->st==PLUME){if(s->volT<.2f)s->vy=0;else s->vy*=-.5f;return;}
  if(sgn(s->vy)==sgn(s->ddy)&&s->ddy!=0&&brise(s,q,0))return;
  if(s->vy>0){
    if((s->st==DASH||s->st==ROUGE)&&!s->dashGround){
      if(s->vx<=.01f)for(int i=-1;i>=-4;i--)if(!posee(s,i)){bougeHE(s,i,false);bougeVE(s,1,false);return;}
      if(s->vx>=-.01f)for(int i=1;i<=4;i++)if(!posee(s,i)){bougeHE(s,i,false);bougeVE(s,1,false);return;}}
    if(s->ddx!=0&&s->ddy>0&&s->vy>0){s->ddx=sgn(s->ddx);s->ddy=0;s->vy=0;s->vx*=1.2f;s->duck=true;}
  }else if(s->vy<0){
    int n=dashAtk(s)&&fabsf(s->vx)<.01f?5:4;
    if(s->vx<=.01f)for(int i=1;i<=n;i++)if(!sol(s,-i,-1)){s->x-=i;s->y-=1;return;}
    if(s->vx>=-.01f)for(int i=1;i<=n;i++)if(!sol(s,i,-1)){s->x+=i;s->y-=1;return;}
    if(s->varT<.15f)s->varT=0;}
  if(s->vy!=0&&entre_reve(s,0,sgn(s->vy)))return;
  s->atk=0; if(s->st==ROUGE)changer(s,ECRASE); s->vy=0;}
static void sauter(Etat*s){s->gbT=0;s->bufJ=0;s->ldj=false;s->grace=0;s->varT=.2f;s->autoJump=false;s->atk=0;s->slideT=1.2f;s->boostT=0;s->vx+=40*s->moveX;s->vy=-105;ajlift(s);s->varV=s->vy;}
static void superSaut(Etat*s){s->gbT=.55f;s->gbY=s->duck?-.55557f:-.70710677f;s->bufJ=0;s->ldj=false;s->grace=0;s->varT=.2f;s->autoJump=false;s->atk=0;s->slideT=1.2f;s->boostT=0;s->vx=260*s->face;s->vy=-105;ajlift(s);if(s->duck){s->duck=false;s->vx*=1.25f;s->vy*=.5f;}s->varV=s->vy;}
static void solLift(const Etat*s,int dx,float*a,float*b){int q;*a=*b=0;if(solq(s,dx,0,&q)&&q>=0){*a=s->b[q].lx;*b=s->b[q].ly;}}
static void sautMur(Etat*s,int d){s->gbT=0;s->duck=false;s->bufJ=0;s->ldj=false;s->grace=0;s->varT=.2f;s->autoJump=false;s->atk=0;s->slideT=1.2f;s->boostT=0;if(s->tient){s->forceX=d;s->forceT=.26f;}else if(s->moveX){s->forceX=d;s->forceT=.16f;}
  if(s->lcx==0&&s->lcy==0&&s->llx==0&&s->lly==0){float a,b;solLift(s,-3*d,&a,&b);metlift(s,a,b);} s->vx=130*d;s->vy=-105;ajlift(s);s->varV=s->vy;}
static void superMur(Etat*s,int d){s->gbT=.55f;s->gbY=-1;s->duck=false;s->bufJ=0;s->ldj=false;s->grace=0;s->varT=.25f;s->autoJump=false;s->atk=0;s->slideT=1.2f;s->boostT=0;s->vx=170*d;s->vy=-160;ajlift(s);s->varV=s->vy;}
static void sautGrimpe(Etat*s){if(!s->ground)s->sta-=27.5f;sauter(s);if(s->moveX==0){s->wallBoostDir=-s->face;s->boostT=.2f;}}
static int lancerDash(Etat*s){s->gbT=.55f;s->dashes--;if(s->dashes<0)s->dashes=0;s->bufX=0;s->ldx=false;return DASH;}
static bool peutDash(const Etat*s){return s->bufX>0&&s->dashCd<=0&&s->dashes>0;}
static bool glisse(const Etat*s,int ay){int X=s->face>0?s->x+4:s->x-5,Y=s->y-hautde(s)+4+ay; return !solide_boite(s,X,Y,X+1,Y+1,NULL)&&!solide_boite(s,X,Y-4+ay,X+1,Y-3+ay,NULL);}
static bool rebordOu(const Etat*s,int*X,int*Y){int h=s->hopSolid; if(h>0){const Bloc*B=&s->b[h-1];*X=(int)B->x;*Y=(int)B->y;return B->col;} const Ent*e=&ent[isol[-2-h]]; if(e->t!=E_LUNE)return false; const Lune*L=&s->lu[(int)e->a];*X=L->ox;*Y=L->oy;return true;}
static void hop(Etat*s){int q; s->hopSolid=0; if(solq(s,s->face,0,&q)){if(q!=-1){int X,Y;s->hopSolid=q>=0?q+1:q;if(rebordOu(s,&X,&Y)){s->hsx=X;s->hsy=Y;}else s->hopSolid=0;} s->hopWait=s->face;s->hopV=s->face*100;}else{s->hopWait=0;s->vx=s->face*100;} s->vy=fmn(s->vy,-120);s->forceX=0;s->forceT=.2f;s->abri=.3f;}
static void finir(Etat*s,int st){if(st==NORMAL){s->boostT=0;s->retT=0;s->hopWait=0;}}
static void bulleFin(Etat*s){const Ent*e=&ent[s->bulE]; float X=floorf(e->x),Y=floorf(e->y+2+(s->duck?3:5.5f)); bougeH(s,X-s->x-s->rx,false);bougeV(s,Y-s->y-s->ry,false);}
static void changer(Etat*s,int st){ s->pkN=0; if(st!=LAUNCH)s->apr=false;
  if(s->st==BULLE&&st!=BULLE)bulleFin(s);
  if(s->st==REVE&&st!=REVE){if(!s->revSaut){s->autoJump=true;s->autoT=0;}if(!norefill&&s->dashes<maxdash)s->dashes=maxdash;s->sta=110;if(s->ddx!=0){s->grace=.1f;}else s->grace=0;s->revSaut=false;}
  if(st==REVE){s->vx=s->ddx*240;s->vy=s->ddy*240;s->revT=.1f;s->sta=110;s->revSaut=false;}
  if(s->st==PLUME&&st!=PLUME&&s->hb){s->hb=false;s->duck=false; if(solide_boite(s,s->x-4,s->y-11,s->x+4,s->y,NULL)){s->y-=2;if(solide_boite(s,s->x-4,s->y-11,s->x+4,s->y,NULL)){s->duck=true;}}}
  if(st==PLUME){s->hb=true;s->vol0=true;s->volN=s->volW=0;s->volT=2;s->volL=0;s->grace=0;}
  if(st==s->st)return; if(s->st==DASH&&(s->coS==1||s->coS==2))s->evDash=true; finir(s,s->st); s->st=st; s->coS=0;s->coT=0;
  if(st==NORMAL)s->maxFall=160;
  if(st==CLIMB){s->roule=false;s->autoJump=false;s->vx=0;s->vy*=.2f;s->slideT=1.2f;s->noMove=.1f;s->boostT=0;s->lastClimb=0;for(int i=0;i<2;i++){if(!sol(s,s->face,0))s->x+=s->face;else break;}}
  if(st==ECRASE)s->noMove=.1f;
  if(st==NAGE){if(s->vy>0)s->vy*=.5f;s->sta=110;}
  if(st==ROUGE){s->dashGround=s->launched=false;s->freeze=3;s->dashCd=.2f;s->refCd=.1f;s->atk=.3f;s->vx=s->vy=s->ddx=s->ddy=0;if(!s->ground&&s->duck&&peut_debout(s))s->duck=false;s->coS=1;}
  if(st==DASH&&envol&&!s->fuite&&!(s->casse>>63))s->fuite=1;
  if(st==DASH){s->dashGround=s->ground;s->launched=false;s->freeze=3;s->dashCd=.2f;s->refCd=.1f;s->slideT=1.2f;s->atk=.3f;s->bdx=s->vx;s->bdy=s->vy;s->vx=s->vy=0;s->ddx=s->ddy=0;
    if(!s->ground&&s->duck&&peut_debout(s))s->duck=false;else if(!s->duck&&(s->demo||s->aimy>0.5f))s->duck=true; s->coS=1;}
}
static int neau; static float eaux[16][4];     // l'eau : on y nage, on y recharge son dash, on saute a la surface
static bool eau(const Etat*s,int dy){int h=hautde(s),b=basde(s);for(int i=0;i<neau;i++)if(rec(s->x-4,s->y-h+dy,s->x+4,s->y-b+dy,eaux[i][0],eaux[i][1],eaux[i][2],eaux[i][3]))return true;return false;}
#define NAGER(s) (eau(s,-8)&&eau(s,0))
static int majNage(Etat*s,int k){
  if(!NAGER(s))return NORMAL; if(peut_debout(s))s->duck=false; if(peutDash(s)){s->bufX=0;s->ldx=false;return DASH;}     // dans l'eau, le dash est gratuit
  bool fond=eau(s,-9); if(!fond&&s->vy>=0&&(k&KG)&&s->sta>=20&&peut_debout(s)&&sgn(s->vx)!=-s->face&&grimpe(s,s->face,0)){if(!sol(s,0,-1)){bougeVE(s,-1,false);s->duck=false;return CLIMB;}}
  float X=(k&KR?1:0)-(k&KL?1:0),Y=(k&KD?1:0)-(k&KU?1:0); if(X!=0&&Y!=0){X*=.70710677f;Y*=.70710677f;} float V=fond?60:80;
  s->vx=app(s->vx,V*X,(fabsf(s->vx)>80&&sgn(s->vx)==sgn(X)?400:600)*DT);
  if(Y==0&&!eau(s,-18))s->vy=app(s->vy,-60,600*DT); else if(Y>=0||eau(s,-9))s->vy=app(s->vy,80*Y,(fabsf(s->vy)>80&&sgn(s->vy)==sgn(Y)?400:600)*DT);
  if(!fond&&s->moveX&&sol(s,s->moveX,0)&&!sol(s,s->moveX,-3))hop(s);
  if(s->bufJ>0&&!eau(s,-14)){sauter(s);return NORMAL;}
  return NAGE;}
// ---- la meduse (Farewell) : on la prend, on plane, on la lance ; libre, elle tombe doucement et rebondit sur les murs
int nme,ime[MME];
static bool meMur(const Etat*s,int x,int y){return solide_boite(s,x-4,y-10,x+4,y,NULL);}
static bool meJT(const Etat*s,int x,int y){for(int i=0;i<njt;i++){const Ent*e=&ent[ijt[i]]; if(jtrec(s,e,x-4,y+1-10,x+4,y+1)&&!jtrec(s,e,x-4,y-10,x+4,y))return true;} return false;}
static bool meSol(const Etat*s,int x,int y){return meMur(s,x,y+1)||meJT(s,x,y);}
static void meH(Etat*s,Med*m,float v,bool cb){m->rx+=v;int n=(int)rintf(m->rx);if(!n)return;m->rx-=n;int d=sgn(n);while(n){if(meMur(s,m->x+d,m->y)){m->rx=0;if(cb)m->vx=-m->vx;return;}m->x+=d;n-=d;}}
static void meV(Etat*s,Med*m,float v,bool cb){m->ry+=v;int n=(int)rintf(m->ry);if(!n)return;m->ry-=n;int d=sgn(n);while(n){if(meMur(s,m->x,m->y+d)||(d>0&&meJT(s,m->x,m->y))){m->ry=0;if(cb)m->vy=m->vy<0?m->vy*-.5f:0;return;}m->y+=d;n-=d;}}
static float medY(const Etat*s,const Med*m){return m->bub?m->y+sinf((s->hor+59)*DT0*1.8849556f):m->y;}      // dans sa bulle, elle ondule d'un pixel
static void lacher(Etat*s,int fx){ if(!s->tient)return; Med*m=&s->me[s->tient-1]; s->tient=0; m->x=s->x;m->y=s->y-12+s->cy;
  if(meMur(s,m->x,m->y)){int k=0;bool ok=false; if(fx)for(k=1;k<=10;k++)if(!meMur(s,m->x+fx*k,m->y)){ok=true;break;} if(ok)m->x+=fx*k;else for(k=0;k<200&&meMur(s,m->x,m->y);k++)m->y++;}
  m->gr=.1f;m->ch=.3f;m->vx=fx*100;m->vy=fx?-40:0;}
static int prendre(Etat*s){ int h=hautde(s),b=basde(s); for(int i=0;i<nme;i++){Med*m=&s->me[i]; if(m->mort||(s->tient!=i+1&&m->ch>0))continue; float Y=medY(s,m); if(s->tient!=i+1&&!rec(s->x-4,s->y-h,s->x+4,s->y-b,m->x-10,Y-16,20,22))continue;
    s->duck=false;s->tient=i+1;s->an=s->at=s->cy=0;s->minH=.35f;m->bub=false;m->vx=m->vy=0;m->hf=.5f;return PRISE;} return 0;}
static void jeter(Etat*s,int my){ if(my==1){lacher(s,0);return;} lacher(s,s->face); s->vx+=80*-s->face;}
static void finPrise(Etat*s,int my){ s->vx=s->pvx;s->vy=fmn(s->pvy,0);s->varT=s->pvT; changer(s,NORMAL); if(!s->tient)return;
  if(s->gbT>0&&s->gbY<0){s->gbT=0;s->vy=fmn(s->vy,-240*fabsf(s->gbY));}else if(s->vy<0)s->vy=fmn(s->vy,-105);
  if(s->ground&&my==1)s->hcd=true;}
static int nfi,ifi[64],nres,ires[32];
static bool filet(int l,int t,int r,int b){for(int i=0;i<nfi;i++){const Ent*e=&ent[ifi[i]]; if(rec(l,t,r,b,e->x,e->y,e->w,e->h))return true;} return false;}
static int portes_[1500]; static void declenche(Etat*s,int i){int p=portes_[i];if(p>=4000&&p<6000){Lune*L=&s->lu[p-4000];int t=ent[i].t;if(t==E_SPRING_U)L->sT=.5f;else{L->dE=1;L->dx=t==E_SPRING_L?-1:1;L->dy=0;}} /* un ressort pousse le bloc de lune qui le porte */ if(p>0&&p<2000){Bloc*B=&s->b[p-1];int t=ent[ibl[p-1]].t;if(t==E_CHUTE&&B->st<3)B->wind=1; if((t==E_CHUTE||t==E_MOTEUR)&&B->st==0){B->st=1;B->tm=t==E_MOTEUR?.2f+DT:.2f;if(t==E_CHUTE)B->wind=1; /* reveille par un ressort, il attend ses 0,4 s quoi qu'elle fasse */}}}      // un ressort qui sert reveille le bloc qui le porte
static void portee(Etat*s){      // la hauteur ou elle tient la meduse suit le dessin du jeu (Sprites.xml, "carry") : elle monte -3, elle tombe -1, debout ou en marche selon le pas
  static const int8_t DEBOUT[9]={-1,-1,-1,0,0,0,0,0,-1},COURT[12]={-1,0,0,0,-3,-2,-1,0,0,0,-3,-1};
  int a=s->st==PRISE?0:!s->ground?(s->vy<0?1:2):fabsf(s->vx)<=25&&s->moveX==0?3:4; if(a!=s->an){s->an=a;s->at=0;}else if(++s->at>=(a==3?54:252))s->at=0;
  s->cy=a==0?0:a==1?-3:a==2?-1:a==3?DEBOUT[s->at/6]:COURT[(int)(s->at/4.2f)%12];}
static void meduses(Etat*s){ for(int i=0;i<nme;i++){Med*m=&s->me[i]; if(m->mort)continue; if(m->ch>0)m->ch-=DT; if(m->gr>0)m->gr-=DT; if(m->lt>0){m->lt-=DT;if(m->lt<=0)m->lx=m->ly=0;} bool tenue=s->tient==i+1; if(tenue){portee(s);m->x=s->x;m->y=s->y-12+s->cy;}
    for(int j=0;j<nbou&&j<32;j++){const Ent*e=&ent[ibo[j]];if(!(s->bou>>j&1)&&rec(m->x-4,m->y-10,m->x+4,m->y,e->x-10,e->y-10,20,20)){s->bou|=1u<<j;if(s->bou==(1u<<nbou)-1)s->porte=1;}}      // une meduse aussi
    if(filet(m->x-4,m->y-10,m->x+4,m->y)){if(tenue){lacher(s,0);}m->mort=true;continue;}
    if(tenue||m->bub)continue;
    if(s->abri<=0){ if(s->vent!=0)meH(s,m,s->vent*.1f*DT*.5f,false); if(s->ventY!=0)meV(s,m,s->ventY*.1f*DT,false); }
    if(m->hf>0)m->hf-=DT;
    if(meSol(s,m->x,m->y)){float t=!meSol(s,m->x+3,m->y)?20:!meSol(s,m->x-3,m->y)?-20:0; m->vx=app(m->vx,t,800*DT);
      if(m->lx==0&&m->ly==0&&(m->px!=0||m->py!=0)){m->vx=m->px;m->vy=fmn(m->py*.6f,0);m->px=m->py=0;if(m->vx!=0&&m->vy==0)m->vy=-60;if(m->vy<0)m->ng=.15f;}else{m->px=m->lx;m->py=m->ly;if(m->ly<0&&m->vy<0)m->vy=0;}}      // le bloc qui la portait s'arrete : elle garde son elan
    else if(m->gr<=0){float g=200; if(m->vy>=-30)g*=.5f; float f=m->vy<0?40:m->hf<=0?40:10; m->vx=app(m->vx,0,f*DT); if(m->ng>0)m->ng-=DT;else m->vy=app(m->vy,s->ventY<0?0:30,g*DT);}
    meH(s,m,m->vx*DT,true);meV(s,m,m->vy*DT,true);
    if(m->x-4<RX){m->x=RX+4;m->vx=-m->vx;}else if(m->x+4>RX+RW){m->x=RX+RW-4;m->vx=-m->vx;}
    if(m->y-10<RY){m->y=RY+10;m->vy=m->vy<0?m->vy*-.5f:0;}else if(m->y-10>RY+RH+16){m->mort=true;continue;}
    for(int j=0;j<nres;j++){const Ent*e=&ent[ires[j]]; float DX,DY; if(fabsf(m->x-e->x)>40||fabsf(m->y-e->y)>60||!suit(s,ires[j],&DX,&DY))continue; if(e->t==E_SPRING_U){if(m->vy>=0&&rec(m->x-4,m->y-10,m->x+4,m->y,e->x+DX-8,e->y+DY-6,16,6)){declenche(s,ires[j]);m->vx*=.5f;m->vy=-160;m->ng=.15f;}}
      else if(e->t==E_SPRING_L||e->t==E_SPRING_R){int d=e->t==E_SPRING_L?1:-1;float X=DX+(d>0?e->x:e->x-6); if(m->vx*d<=0&&rec(m->x-4,m->y-10,m->x+4,m->y,X,e->y+DY-8,6,16)){declenche(s,ires[j]);float dy=e->y+DY+5-m->y;dy=dy<-4?-4:dy>4?4:dy;meV(s,m,dy,false);m->vx=160*d;m->vy=-80;m->ng=.1f;}}}}}
static int majNormal(Etat*s,int k,int my){
  float la,lb;lift(s,&la,&lb); bool grab=k&KG,jh=k&KJ;
  if(lb<0&&s->wasGround&&!s->ground&&s->vy>=0)s->vy=lb;
  bool tenait=s->tient; if(tenait){ if(!grab&&s->minH<=0)jeter(s,my);
    if(!s->duck&&s->ground&&my==1&&s->vy>=0&&!s->hcd){lacher(s,0);s->duck=true;}else if(s->ground&&s->duck&&s->vy>=0){if(peut_debout(s))s->duck=false;else lacher(s,0);}else if(s->ground&&my!=1&&s->hcd)s->hcd=false;}
  if(!tenait&&grab&&s->sta>=20&&!s->duck){ if(nme&&prendre(s))return PRISE;
    if(s->vy>=0&&sgn(s->vx)!=-s->face){
      if(grimpe(s,s->face,0)){s->duck=false;return CLIMB;}
      if(my<1&&s->ventY<=0)for(int i=1;i<=2;i++)if(!sol(s,0,-i)&&grimpe(s,s->face,-i)){bougeVE(s,-i,false);s->duck=false;return CLIMB;}}}
  if(!tenait&&peutDash(s)){ajlift(s);return lancerDash(s);}
  if(tenait){}else if(s->duck){if(s->ground&&my!=1&&peut_debout(s))s->duck=false; else if(s->ground&&my!=1&&s->vx==0)for(int i=4;i>0;i--){s->duck=false;bool r=!sol(s,i,0),l=!sol(s,-i,0);s->duck=true;if(r){bougeH(s,50*DT,false);break;}if(l){bougeH(s,-50*DT,false);break;}}}
  else if(s->ground&&my==1&&s->vy>=0)s->duck=true;
  if(s->duck&&s->ground)s->vx=app(s->vx,0,500*DT);
  else{float V=90,m=s->ground?1:.65f; if(s->tient&&!s->ground){V=108.00001f;m*=.5f;} if(espace)V*=.6f; if(s->ground&&s->cold)m*=.3f; if(fabsf(s->vx)>V&&sgn(s->vx)==s->moveX)s->vx=app(s->vx,V*s->moveX,400*m*DT);else s->vx=app(s->vx,V*s->moveX,1000*m*DT);}
  float G=espace?.6f:1; if(s->tient&&s->forceT<=0)s->maxFall=app(s->maxFall,my==1?120:s->wUp?(my==-1?-32:0):my==-1?24:40,300*DT); else if(my==1&&s->vy>=160*G)s->maxFall=app(s->maxFall,240*G,300*DT);else s->maxFall=app(s->maxFall,160*G,300*DT);
  if(!s->ground){float mx=s->maxFall; if(s->tient)s->hcd=my==1;
    if((s->moveX==s->face||(s->moveX==0&&grab))&&my!=1){
      if(s->vy>=0&&s->slideT>0&&!s->tient&&bornes(s,s->face)&&sol(s,s->face,0)&&peut_debout(s)){s->duck=false;s->wallDir=s->face;}
      if(s->wallDir){if(grab)s->trig=s->wallDir; /* glisser en tenant la prise : le bloc l'emporte */ if(s->slideT>.6f&&boosteur(s,s->wallDir,true,s->wallDir,0))s->slideT=.6f; /* la glace freine deux fois moins */ float u=s->slideT/1.2f;mx=160*G+(20-160*G)*u;}}
    float m=fabsf(s->vy)<40&&(jh||s->autoJump)?.5f:1; if(s->tient&&s->forceT<=0)m*=.5f; s->vy=app(s->vy,mx,900*m*G*DT);}
  if(s->varT>0){if(s->autoJump||jh)s->vy=fmn(s->vy,s->varV);else s->varT=0;}
  if(s->bufJ>0){
    if(s->grace>0)sauter(s);
    else if(peut_debout(s)){
      if(murSaut(s,1)){if(s->face==1&&grab&&!s->tient&&s->sta>0&&!boosteur(s,1,true,3,0))sautGrimpe(s);else if(dashAtk(s)&&fabsf(s->ddx)<=.2f&&s->ddy<=-.75f)superMur(s,-1);else sautMur(s,-1);}
      else if(murSaut(s,-1)){if(s->face==-1&&grab&&!s->tient&&s->sta>0&&!boosteur(s,-1,true,-3,0))sautGrimpe(s);else if(dashAtk(s)&&fabsf(s->ddx)<=.2f&&s->ddy<=-.75f)superMur(s,1);else sautMur(s,1);}
      else if(neau&&eau(s,2))sauter(s);}}
  return NORMAL;}
static int majGrimpe(Etat*s,int k,int my){
  s->noMove-=DT; if(s->ground)s->sta=110;
  if(s->bufJ>0&&(!s->duck||peut_debout(s))){if(s->moveX==-s->face)sautMur(s,-s->face);else sautGrimpe(s);return NORMAL;}
  if(peutDash(s)){ajlift(s);return lancerDash(s);}
  if(!(k&KG)){ajlift(s);return NORMAL;}
  if(!sol(s,s->face,0)){if(s->vy<0){if(s->roule)ajlift(s);else hop(s);}return NORMAL;}
  bool roule=boosteur(s,s->face,false,0,0);
  s->roule=roule&&s->noMove<=0; if(s->roule){s->vy=app(s->vy,-160,600*DT);metlift(s,0,fmx(s->vy,-80));}
  else{float t=0;bool slip=false;
    if(s->noMove<=0){
      if(boosteur(s,s->face,true,s->face,0))slip=true;
      else if(my==-1){t=-45;if(sol(s,0,-1)||((sol(s,0,-6)||pics_dash(s,s->face*8,0))&&glisse(s,-1))){if(s->vy<0)s->vy=0;t=0;slip=true;}else if(glisse(s,0)){hop(s);return NORMAL;}}
      else if(my==1){t=80;if(s->ground){if(s->vy>0)s->vy=0;t=0;}}
      else slip=true;}
    else slip=true;
    s->lastClimb=sgn(t); if(slip&&glisse(s,0))t=30; s->vy=app(s->vy,t,900*DT);}
  if(my!=1&&s->vy>0&&!sol(s,s->face,1))s->vy=0;
  if(s->noMove<=0){if(s->lastClimb==-1)s->sta-=100/2.2f*DT;else if(s->lastClimb==0)s->sta-=10*DT;}
  if(s->sta<=0){ajlift(s);return NORMAL;}
  return CLIMB;}
static int majDash(Etat*s,int k){
  if(nme&&!s->tient&&s->st==DASH&&(s->ddx!=0||s->ddy!=0)&&(k&KG)&&s->sta>=20&&peut_debout(s)&&prendre(s))return PRISE;
  if(s->ddy==0){
    for(int i=0;i<njt;i++){Ent*e=&ent[ijt[i]];int EY=e->a>0?s->p[(int)e->a-1].y:(int)e->y+(e->b<0?s->lu[(int)-e->b-1].oy:0); if(jtrec(s,e,s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s))&&s->y-EY<=6&&!pics_dash(s,0,EY-s->y)){bougeVE(s,EY-s->y,false);}}
    if(peut_debout(s)&&s->bufJ>0&&s->grace>0){superSaut(s);return NORMAL;}}
  if(s->bufJ>0&&peut_debout(s)){bool sup=fabsf(s->ddx)<=.2f&&s->ddy<=-.75f;
    if(murSaut(s,1)){if(sup)superMur(s,-1);else if(s->face==1&&(k&KG)&&!s->tient&&s->sta>0&&!boosteur(s,1,true,3,0))sautGrimpe(s);else sautMur(s,-1);return NORMAL;}
    if(murSaut(s,-1)){if(sup)superMur(s,1);else if(s->face==-1&&(k&KG)&&!s->tient&&s->sta>0&&!boosteur(s,-1,true,-3,0))sautGrimpe(s);else sautMur(s,1);return NORMAL;}}
  return DASH;}
static float ANGL(float a){while(a>3.14159265f)a-=6.2831853f;while(a<=-3.14159265f)a+=6.2831853f;return a;}
static int majPlume(Etat*s,int k,int mx,int my){ // le vol de la plume : elle tourne de 320 degres par seconde vers la direction tenue
  if(s->vol0){float n=sqrtf(s->vx*s->vx+s->vy*s->vy),d=1000*DT;if(n<=d)s->vx=s->vy=0;else{s->vx-=s->vx/n*d;s->vy-=s->vy/n*d;}return PLUME;}
  float X=mx,Y=my,n=sqrtf(X*X+Y*Y),v=sqrtf(s->vx*s->vx+s->vy*s->vy),ux,uy,but; bool vide=n==0; float DX=mx,DY=my; if(vide){X=s->volX;Y=s->volY;}else{X/=n;Y/=n;}
  if(v>0){float a=atan2f(s->vy,s->vx),b=atan2f(Y,X),d=ANGL(b-a),mm=5.5850534f*DT; if(fabsf(d)<=mm)a=b;else a+=d>0?mm:-mm; ux=cosf(a);uy=sinf(a);}else{ux=X;uy=Y;}
  s->volX=ux;s->volY=uy;
  if(vide){s->volL=0;but=91;}else if(ux*DX+uy*DY>=.45f){s->volL=app(s->volL,1,DT);but=140+50*s->volL;}else{s->volL=0;but=140;}
  v=app(v,but,1000*DT);s->vx=ux*v;s->vy=uy*v;
  if(s->bufJ>0){if(sol(s,0,3)||jt_dehors(s,3)){sauter(s);return NORMAL;}if(murSaut(s,-1)){sautMur(s,1);return NORMAL;}if(murSaut(s,1)){sautMur(s,-1);return NORMAL;}}
  if(k&KG){int d=0;if(s->moveX!=-1&&grimpe2(s,1))d=1;else if(s->moveX!=1&&grimpe2(s,-1))d=-1;if(d){s->face=d;return CLIMB;}}
  if(peutDash(s))return lancerDash(s);
  s->volT-=DT; if(s->volT<=0){if(my==-1)s->vy=-100;if(my<1){s->varV=s->vy;s->autoJump=true;s->autoT=0;s->varT=.2f;}if(s->vy>0)s->vy=0;if(fabsf(s->vx)>140)s->vx=140*sgn(s->vx);return NORMAL;}
  return PLUME;}
static void routinePlume(Etat*s,int mx,int my){ if(!s->vol0)return; s->volN++; if(s->volN>=20&&(s->volW||(s->vx==0&&s->vy==0)))s->volW++;
  if(s->volW>=8){s->vol0=false;s->volT=2;s->dashes=maxdash;s->sta=110;float X=mx,Y=my;if(!mx&&!my)X=s->face;s->vx=X*250;s->vy=Y*250;s->volX=X;s->volY=Y;}}
static void routineDash(Etat*s){       // la suite du dash, image par image
  if(s->coS==1){s->coS=2;return;}
  if(s->coS==2){s->evDash=true;float X=s->aimx*240,Y=s->aimy*240; if(s->st!=ROUGE&&sgn(s->bdx)==sgn(X)&&fabsf(s->bdx)>fabsf(X))X=s->bdx; if(neau&&s->st!=ROUGE&&eau(s,0)){X*=.75f;Y*=.75f;} s->vx=X;s->vy=Y;s->ddx=s->aimx;s->ddy=s->aimy;s->gbY=s->ddy; if(s->ddx!=0)s->face=sgn(s->ddx);
    if(s->st!=ROUGE&&s->ground&&s->ddx!=0&&s->ddy>0&&s->vy>0){s->ddx=sgn(s->ddx);s->ddy=0;s->vy=0;s->vx*=1.2f;s->duck=true;}
    s->coS=s->st==ROUGE?9:3;s->coT=.15f;return;}
  if(s->coS==3){if(s->coT>0){s->coT-=DT;return;} s->autoJump=true;s->autoT=0;if(s->ddy<=0){s->vx=s->ddx*160;s->vy=s->ddy*160;}if(s->vy<0)s->vy*=.75f;changer(s,NORMAL);}}
static int majBulle(Etat*s,int mx,int my){     // elle glisse vers le centre de la bulle (et un peu vers la direction tenue), puis part en dash
  const Ent*e=&ent[s->bulE]; float ax=mx,ay=my; /* la diagonale du clavier n'est pas normalisee ici */ float X=s->x+s->rx,Y=s->y+s->ry,gx_=e->x+3*ax,gy_=e->y+2+(s->duck?3:5.5f)+3*ay,dx=gx_-X,dy=gy_-Y,n=sqrtf(dx*dx+dy*dy),d=80*DT;
  if(n>d){dx=dx/n*d;dy=dy/n*d;} bougeH(s,dx,false);bougeV(s,dy,false); s->bulT++;
  if(s->bufX>0){s->bufX=0;s->ldx=false;return e->a>0?ROUGE:DASH;} return BULLE;}
static int majRouge(Etat*s,int k){ if(peutDash(s))return lancerDash(s); int n=majDash(s,k); return n==DASH?ROUGE:n;}     // la bulle rouge file tout droit jusqu'a un mur ou un nouveau dash
static int majEcrase(Etat*s,int k){ s->vx=app(s->vx,0,800*DT);s->vy=app(s->vy,0,800*DT);
  if(s->bufJ>0){if(s->ground)sauter(s);else if(murSaut(s,1)){if(s->face==1&&(k&KG)&&s->sta>0)sautGrimpe(s);else sautMur(s,-1);}else if(murSaut(s,-1)){if(s->face==-1&&(k&KG)&&s->sta>0)sautGrimpe(s);else sautMur(s,1);}else s->bufJ=0;return NORMAL;}
  if(peutDash(s))return lancerDash(s); if((k&KG)&&grimpe(s,s->face,0))return CLIMB; if(s->noMove>0){s->noMove-=DT;return ECRASE;} return NORMAL;}
static void geler(Etat*s,int n);
static int majReve(Etat*s,int k){     // elle traverse le bloc de reve tout droit
  s->rx+=s->vx*DT;int n=(int)rintf(s->rx);s->rx-=n;s->x+=n; s->ry+=s->vy*DT;n=(int)rintf(s->ry);s->ry-=n;s->y+=n; if(s->revT>0)s->revT-=DT;
  if(touche(s,0,0,true))return REVE;
  if(sol(s,0,0)){bool ok=false; for(int i=1;i<=5&&!ok;i++)for(int j=-1;j<=1&&!ok;j+=2)for(int a=1;a<=5&&!ok;a++)for(int b=-1;b<=1&&!ok;b+=2)if(!sol(s,i*j,a*b)){s->x+=i*j;s->y+=a*b;ok=true;} if(!ok){tuer(s);return REVE;}}
  if(s->revT>0)return REVE;
  geler(s,3);
  if(s->bufJ>0&&s->ddx!=0){s->revSaut=true;sauter(s);return NORMAL;}
  if(s->ddy>=0||s->ddx!=0){if(s->ddx>0&&sol(s,-5,0))bougeHE(s,-5,false);else if(s->ddx<0&&sol(s,5,0))bougeHE(s,5,false);}
  if((k&KG)&&s->moveX&&grimpe(s,s->moveX,0)){s->face=s->moveX;return CLIMB;}
  return NORMAL;}
static void geler(Etat*s,int n){if(s->freeze<n)s->freeze=n;}
static void rebond(Etat*s,int y){ // sauter sur une boule de glace
  bool d=s->duck;s->duck=false;bougeVE(s,y-s->y,false);if(!norefill&&s->dashes<maxdash)s->dashes=maxdash;s->sta=110;if(s->st!=NORMAL)changer(s,NORMAL);s->grace=0;s->varT=.2f;s->autoJump=true;s->autoT=.1f;s->atk=0;s->slideT=1.2f;s->boostT=0;s->varV=s->vy=-140;s->duck=d;}
static _Thread_local int KMX;
static void rebondF(Etat*s,float y){rebond(s,s->y+(int)(y-s->y));s->launched=false;}
static inline float poX(const Pois*p,const Ent*e){float f=e->x+3*sinf((e->c-e->a-61)*.05235988f);return f+(float)rint(p->x-f);} static inline float poY(const Pois*p,const Ent*e){float f=e->y+2*sinf((e->c-e->a-61)*.02617994f);return f+(float)rint(p->y-f);}      // le jeu le deplace par pixels entiers depuis sa position de depart
int npo,ipo[MPO];
static bool vueLibre(const Etat*s,float x0,float y0,float x1,float y1){float d=fmx(fabsf(x1-x0),fabsf(y1-y0));int n=(int)(d/3)+1;for(int i=0;i<=n;i++){int x=(int)floorf(x0+(x1-x0)*i/n),y=(int)floorf(y0+(y1-y0)*i/n);if(solide_boite(s,x,y,x+1,y+1,NULL))return false;}return true;}
static void poissonExplose(Etat*s,Pois*p,bool contact){      // il la projette sur le cote, puis disparait deux secondes et demie
  float cy=s->y-(contact?(s->duck?4:6.5f):(s->duck?3:5.5f)); int h=hautde(s); extern bool cercle2(float,float,float,float,float,float,float);
  if(cercle2(p->x,p->y,40,s->x-4,s->y-h,s->x+4,s->y)&&vueLibre(s,p->x,p->y,s->x,cy)){geler(s,6); float vx=s->x-p->x,vy=cy-p->y; if(vx!=0){vx=sgn(vx);vy=0;}else vy=vy>0?1:-1;
    s->vx=280*vx;s->vy=280*vy;if(s->vy<=50){s->vy=fmn(-150,s->vy);s->autoJump=true;} if(s->vx!=0&&KMX==sgn(s->vx))s->vx*=1.2f; if(!norefill&&s->dashes<maxdash)s->dashes=maxdash; s->sta=110;s->dashCd=.2f; if(s->st!=LAUNCH)changer(s,LAUNCH);}
  for(int j=0;j<nbou&&j<32;j++){const Ent*e=&ent[ibo[j]];if(!(s->bou>>j&1)&&cercle2(p->x,p->y,40,e->x-8,e->y-8,e->x+8,e->y+8)){s->bou|=1u<<j;if(s->bou==(1u<<nbou)-1)s->porte=1;}}      // l'explosion allume aussi les interrupteurs
  p->st=2;p->tg=150;}
static void poissons(Etat*s){ for(int i=0;i<npo;i++){Pois*p=&s->po[i];const Ent*e=&ent[ipo[i]]; if(p->nh>0)p->nh--; if(p->st!=2&&p->ne>0)p->ne--; int h=hautde(s); extern bool cercle2(float,float,float,float,float,float,float);
    if(p->st==2){if((p->tg-=DT*60)<=.001f){p->st=0;p->x=p->ax=e->x+3*sinf((e->c-e->a-61)*.05235988f);p->y=p->ay=p->ly=e->y+2*sinf((e->c-e->a-61)*.02617994f);p->ph=0;p->hs=p->hx=0;p->ne=30;}continue;}
    if(p->st==0){p->ph+=DT*60;if(p->ph>=240)p->ph-=240;p->x=p->ax+3*sinf(p->ph*.05235988f);p->y=p->ay+2*sinf(p->ph*.02617994f);}
    else{p->ly=poY(p,e);       // lance : il avance, rebondit sur les murs, ralentit
      #define LIBRE(X,Y) (!solide_boite(s,(X)-6,(Y)-5,(X)+6,(Y)+5,NULL))
      int X=(int)rintf(p->x),Y=(int)rintf(p->y); if(p->hx!=0){double x=p->x+(double)(p->hx*DT);int n=(int)rint(x),d=n>X?1:-1; while(X!=n){if(!LIBRE(X+d,Y)){x=X;p->hx*=-.8f;break;}X+=d;} p->x=x;}
      if(p->hs!=0){double y=p->y+(double)(p->hs*DT);int n=(int)rint(y),d=n>Y?1:-1; while(Y!=n){if(!LIBRE(X,Y+d)){y=Y; if(d>0){bool ok=false;for(int a=-1;a<=1&&!ok;a+=2)for(int b=1;b<=2&&!ok;b++)if(LIBRE(X+a*b,Y)&&LIBRE(X+a*b,Y+1)){p->x+=a*b;ok=true;}if(!ok)p->hs*=-.2f;}break;}Y+=d;} p->y=y;}
      p->ay=poY(p,e);p->ax=poX(p,e); p->hx=app(p->hx,0,150*DT); float v=hypotf(p->hx,p->hs),q=320*DT; if(v<=q)p->hx=p->hs=0;else{p->hx-=p->hx/v*q;p->hs-=p->hs/v*q;}
      if(p->y-5>=RY+RH+5){p->st=2;p->tg=150;continue;}}
    if(p->ne<=0&&fabsf(s->x-p->x)<37&&fabsf(s->y-p->y)<46&&s->y-(s->duck?3:5.5f)>=poY(p,e)+1&&cercle2(poX(p,e),poY(p,e),32,s->x-4,s->y-h,s->x+4,s->y)&&vueLibre(s,p->x,p->y,s->x,s->y-(s->duck?3:5.5f))){poissonExplose(s,p,false);continue;}
    for(int j=0;j<nres;j++){const Ent*r=&ent[ires[j]]; float DX,DY; if(fabsf(r->x-p->x)>30||fabsf(r->y-p->y)>160||!suit(s,ires[j],&DX,&DY))continue; int X=(int)rintf(p->x),Y=(int)rintf(p->y),R0=(int)(r->x+DX),R1=(int)(r->y+DY);       // les ressorts le relancent
      if(r->t==E_SPRING_U){if(p->hs>=0&&rec(X-6,Y-5,X+6,Y+5,R0-8,R1-10,16,10)){declenche(s,ires[j]);p->st=1;p->hx=0;p->hs=-224;p->x=app(p->x,R0,4);p->ax=p->x;}}
      else{int d=r->t==E_SPRING_L?1:-1; if(p->hx*d<=60&&rec(X-6,Y-5,X+6,Y+5,d>0?R0:R0-12,R1-8,12,16)){declenche(s,ires[j]);p->st=1;p->hx=280*d;p->hs=0;p->y=app(p->y,R1,4);p->ay=p->y;}}}
    if(p->st==1&&p->hs==0&&p->hx==0){p->st=0;p->ph=0;p->x=p->ax=poX(p,e);p->y=p->ay=p->ly=poY(p,e);      /* le jeu efface le reste du deplacement, pas la decimale de depart */ }}}
static float MBUT[4]; static int nMBUT=0;   // ou la meduse lachee doit flotter pour que l'etape compte
static bool medBut(const Etat*s){for(int i=0;i<nme;i++){const Med*m=&s->me[i];if(!m->mort&&m->x>=MBUT[0]&&m->x<=MBUT[0]+MBUT[2]&&m->y>=MBUT[1]&&m->y<=MBUT[1]+MBUT[3])return true;}return false;}
int ATTENDRE=0;   // un but d'etape ne compte qu'apres la partie deja trouvee
float phB[8]; static int nfe; static int ife[32];
void feuPlace(const Etat*s,int e,int i,float*X,float*Y){   // la boule i du circuit e : elle fait le tour de ses points a vitesse constante
  const Ent*f=&ent[e]; float L=f->cum[f->n-1],p=fmodf((float)i/f->a+f->b/f->a+(f->w==1?26.5f*DT+.5f*(s->feu-60*DT):s->feu)*60.f/L*f->c,1.f)*L; int k=1; while(k<f->n-1&&p>f->cum[k])k++;
  float u=(p-f->cum[k-1])/(f->cum[k]-f->cum[k-1]); *X=f->nx[k-1]+(f->nx[k]-f->nx[k-1])*u; *Y=f->ny[k-1]+(f->ny[k]-f->ny[k-1])*u;}
static int KEVMAX=0,SURKEV=0; static bool kevAvant(const Etat*s){for(int i=0;i<nb;i++)if(ent[ibl[i]].t==E_KEVIN&&(s->b[i].x>KEVMAX||(SURKEV&&(s->x<s->b[i].x-3||s->x>s->b[i].x+ent[ibl[i]].w+3||fabsf(s->y-s->b[i].y)>1.5f))))return false;return true;}   // le gros bloc n'a pas pris trop d'avance
static bool enColonne(const Etat*s){for(int i=0;i<nb;i++)if(ent[ibl[i]].t==E_KEVIN&&s->b[i].x!=(int)ent[ibl[i]].x)return false;return true;}   // le gros bloc n'a pas ete pousse de cote
static inline bool cercle(float cx,float cy,float r,float l,float t,float rr,float b){float x=cx<l?l:cx>rr?rr:cx,y=cy<t?t:cy>b?b:cy;x-=cx;y-=cy;return x*x+y*y<r*r;}
bool cercle2(float a,float b,float c,float d,float e,float f,float g){return cercle(a,b,c,d,e,f,g);}
static void tuer(Etat*s){s->dead=true;}
static float LX,LY;      // decalage de la camera : elle regarde plus loin devant
static bool aNeige; static float cible_camx(const Etat*s){float v=s->x-160+LX+(s->st==ROUGE?48*sgn(s->vx):s->st==PLUME?s->vx*.2f:0);if(v>RX+RW-320)v=RX+RW-320;if(v<RX)v=RX;return v;}
static float cible_cam(const Etat*s){float v=s->y-90+LY+(s->st==ROUGE?48*sgn(s->vy):s->st==PLUME?s->vy*.2f:0);if(v>RY+RH-180)v=RY+RH-180;if(v<RY)v=RY;return v;}
static void lave(Etat*s){ if(ilave<0)return; const Ent*e=&ent[ilave];
  if(e->t==E_LAVE){ if(s->laveDort){if(!(e->a>0))s->lave=app(s->lave,s->y+32,s->neuve?32*DT:0); if(!s->neuve)s->laveDort=false;}
    else{float n=s->cam+180-12; if(s->lave>n+96)s->lave=n+96; float v=s->lave<=n?1-.5f*fmn(1,(n-s->lave)/32):1+fmn(1,(s->lave-n)/96); s->lave-=30*v*DT;}}
  else{ if(s->laveDort){s->lave=app(s->lave,RY+RH-14,128*DT); if(s->x>=e->x&&!s->neuve)s->laveDort=false;} else s->lave+=(s->cold?20:-20)*DT; }}
#define NCOL 512
static int ncol[NCOL],ndyn,inr[1500],inr2[1500]; static short lcol[NCOL][250],ldyn[1500];   // les pics sont ranges par colonnes de 16 pixels, pour ne regarder que les plus proches
static void ranger(void){ int nr=0,nt=0,bit=0,nbu=0,nq=0; memset(ncol,0,sizeof ncol);ndyn=0;
  for(int i=0;i<nent;i++){const Ent*e=&ent[i];int t=e->t; inr[i]=inr2[i]=0;
    if(t==E_REFILL||t==E_REFILL2||t==E_PLUME||t==E_BULLE)inr[i]=nr++; else if(t==E_BUMPER){inr[i]=nr++;inr2[i]=nbu++;} else if(t==E_TOGGLE)inr[i]=nt++; else if(t==E_PIQ)inr[i]=nq++; else if(t==E_FIRE){inr[i]=bit;bit+=(int)e->a;}
    if(t==E_BOUNCE||t==E_BOOSTER||t==E_JT||t==E_SOLID||t==E_DASHBLOC||t==E_CASS||(t>=E_ZIP&&t<=E_CHUTE)||t==E_MOTEUR||t==E_GRILLE||t==E_KEVIN||t==E_BOITE)continue;
    portes_[i]=0; if(t==E_SPINNER&&e->a>0)for(int k=0;k<nb;k++){const Ent*B=&ent[ibl[k]]; if(cercle(e->x,e->y,6,B->x,B->y,B->x+B->w,B->y+B->h)||rec(e->x-8,e->y-3,e->x+8,e->y+1,B->x,B->y,B->w,B->h))portes_[i]=k+1;}
    if(t==E_PIQ)for(int k=0;k<nb;k++){const Ent*B=&ent[ibl[k]]; int d=(int)e->a; float X=d==2?e->x-1:d==3?e->x-1:e->x,Y=d==0?e->y-1:d==1?e->y-1:e->y,W=d<2?e->w:2,H=d<2?2:e->h; if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=k+1;}      // ces pics-la bougent aussi avec leur bloc
    if(t==E_POUSSIERE&&e->a>=3){float X=e->nx[0],Y=e->ny[0]; for(int k=0;k<nb;k++){const Ent*B=&ent[ibl[k]];if(X>=B->x&&X<B->x+B->w&&Y>=B->y&&Y<B->y+B->h)portes_[i]=k+1;} for(int k=0;k<nent&&!portes_[i];k++){const Ent*B=&ent[k];if(B->t==E_LUNE&&X>=B->x&&X<B->x+B->w&&Y>=B->y&&Y<B->y+B->h)portes_[i]=4000+(int)B->a;}}      // une boule qui tourne autour d'un bloc bouge avec lui
    if(t<=E_SPIKE_R||(t>=E_SPRING_U&&t<=E_SPRING_R))for(int k=0;k<nb;k++){const Ent*B=&ent[ibl[k]]; float X=e->x,Y=e->y,W=3,H=3; if(t==E_SPIKE_U){Y-=2;W=e->w;}else if(t==E_SPIKE_D){Y-=1;W=e->w;}else if(t==E_SPIKE_L){X-=2;H=e->h;}else if(t==E_SPIKE_R){X-=1;H=e->h;}else if(t==E_SPRING_U){X-=8;Y-=2;W=16;}else{X-=1;W=2;Y-=8;H=16;}      // les ressorts aussi suivent leur bloc
      if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=k+1;}
    if(t<=E_SPIKE_R&&!portes_[i])for(int k=0;k<nent;k++){const Ent*B=&ent[k]; if(B->t!=E_SOLID||B->b<=0)continue; float X=e->x,Y=e->y,W=3,H=3; if(t==E_SPIKE_U){Y-=2;W=e->w;}else if(t==E_SPIKE_D){Y-=1;W=e->w;}else if(t==E_SPIKE_L){X-=2;H=e->h;}else{X-=1;H=e->h;}
      if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=2000+k;}   // sur une grille : ils glissent avec elle
    if(nlu&&!portes_[i]&&(t<=E_SPIKE_R||(t>=E_SPRING_U&&t<=E_SPRING_R)))for(int k=0;k<nent;k++){const Ent*B=&ent[k]; if(B->t!=E_LUNE)continue; float X=e->x,Y=e->y,W=3,H=3; if(t==E_SPIKE_U){Y-=2;W=e->w;}else if(t==E_SPIKE_D){Y-=1;W=e->w;}else if(t==E_SPIKE_L){X-=2;H=e->h;}else if(t==E_SPIKE_R){X-=1;H=e->h;}else if(t==E_SPRING_U){X-=8;Y-=2;W=16;}else{X-=1;W=2;Y-=8;H=16;}
      if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=4000+(int)B->a;}   // pose sur un bloc de lune
    if(t<=E_SPIKE_R&&!portes_[i])for(int k=0;k<nrv;k++){const Ent*B=&ent[irv[k]]; float X=e->x,Y=e->y,W=3,H=3; if(t==E_SPIKE_U){Y-=2;W=e->w;}else if(t==E_SPIKE_D){Y-=1;W=e->w;}else if(t==E_SPIKE_L){X-=2;H=e->h;}else{X-=1;H=e->h;}
      if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=6000+irv[k];}   // sur un bloc de reve qui bouge
    if((t<=E_SPIKE_R||(t>=E_SPRING_U&&t<=E_SPRING_R))&&!portes_[i])for(int k=0;k<nent;k++){const Ent*B=&ent[k]; if(B->t!=E_CASS)continue; float X=e->x,Y=e->y,W=3,H=3; if(t==E_SPIKE_U){Y-=2;W=e->w;}else if(t==E_SPIKE_D){Y-=1;W=e->w;}else if(t==E_SPIKE_L){X-=2;H=e->h;}else if(t==E_SPIKE_R){X-=1;H=e->h;}else if(t==E_SPRING_U){X-=8;Y-=2;W=16;}else{X-=1;W=2;Y-=8;H=16;}
      if(rec(X,Y,X+W,Y+H,B->x,B->y,B->w,B->h))portes_[i]=-(k+1);}   // sur un bloc-cassette : ils disparaissent avec lui
    if((t>E_SPINNER&&t!=E_KILL)||portes_[i]){ldyn[ndyn++]=i;continue;}
    float a=e->x,b=e->x+3; if(t==E_SPIKE_U||t==E_SPIKE_D)b=e->x+e->w;else if(t==E_SPIKE_L)a=e->x-3;else if(t==E_SPINNER){a=e->x-9;b=e->x+9;}else if(t==E_KILL)b=e->x+e->w;
    int c0=((int)a-8-gx)>>4,c1=((int)b+8-gx)>>4; if(c0<0)c0=0; if(c1>=NCOL)c1=NCOL-1; for(int k=c0;k<=c1;k++){if(ncol[k]<250)lcol[k][ncol[k]++]=i;else{fprintf(stderr,"colonne pleine\n");exit(1);}}}
  memset(nscol,0,sizeof nscol); memset(nlum,0,sizeof nlum); for(int i=0;i<nsol;i++){const Ent*e=&ent[isol[i]]; int m=e->t==E_LUNE?9:1,c0=((int)floorf(e->x)-gx-m)>>4,c1=((int)ceilf(e->x+e->w)-gx+m)>>4; if(c0<0)c0=0; for(int c=c0;c<=c1&&c<NCS;c++){if(nscol[c]>=100){fprintf(stderr,"colonne de murs pleine\n");exit(1);}scol[c][nscol[c]++]=i;}}
  for(int g=0;g<nlu;g++){lub[g][0]=lub[g][1]=1e9f;lub[g][2]=lub[g][3]=-1e9f;for(int i=0;i<nent;i++){const Ent*e=&ent[i];if(!((e->t==E_LUNE&&(int)e->a==g)||(e->t==E_JT&&e->b==-1-g))||nlum[g]>=119)continue;lum[g][nlum[g]++]=i;lub[g][0]=fmn(lub[g][0],e->x);lub[g][1]=fmn(lub[g][1],e->y);lub[g][2]=fmx(lub[g][2],e->x+e->w);lub[g][3]=fmx(lub[g][3],e->y+e->h);}}
  memset(obg,0,sizeof obg); obT=nsol>380; for(int i=0;i<nsol;i++){const Ent*e=&ent[isol[i]]; if((e->t==E_SOLID&&e->b>0)||(e->t==E_REVE&&e->n)){obT=true;continue;} // une grille qui glisse peut etre n'importe ou
    int lu=e->t==E_LUNE,c0=((int)floorf(e->x)-gx-lu*9)>>3,c1=((int)ceilf(e->x+e->w)-gx+lu*9)>>3,r0=((int)floorf(e->y)-gy-lu*14)>>3,r1=((int)ceilf(e->y+e->h)-gy+lu*27)>>3; if(c0<0)c0=0; if(r0<0)r0=0; for(int j=r0;j<=r1&&j<gh;j++)for(int k=c0;k<=c1&&k<gw;k++){float X=gx+k*8,Y=gy+j*8; if(!lu&&(X>=e->x+e->w||Y>=e->y+e->h))continue; obg[j][k]|=e->t==E_SOLID&&e->b==0&&X>=e->x&&Y>=e->y&&X+8<=e->x+e->w&&Y+8<=e->y+e->h?2:1;}}}
static void contacts(Etat*s){   // tout ce qui reagit quand Madeline le touche
  float l=s->x-4,r=s->x+4,t=s->y-(s->duck?6:11),b=s->y-2; if(s->hb){l=s->x-3;r=s->x+3;t=s->y-9;b=s->y-3;} float phantome=0;(void)phantome;
  int co=(s->x-gx)>>4; if(co<0)co=0;else if(co>=NCOL)co=NCOL-1;
  if(s->oE==3&&r>s->ox-11&&l<s->ox+17&&b>s->oy-11&&t<s->oy-5&&b<=s->oy-4){s->freeze=12;rebond(s,s->y+(int)(s->oy-8-s->y));s->oE=6;}     // un saut sur sa tete pendant la charge : elle rebondit, dash rendu
  if(s->oE&&s->oE<4&&cercle(s->ox+3,s->oy+4,14,l,t,r,b)){tuer(s);return;}
#ifdef CHASSE
  for(int j=0;j<nriv;j++){int q=s->rn-1-24*j; if(q<90)break; q=q<92?0:q-92; const int*p=s->rh[q%192]; if(rec(l,t,r,b,p[0]-3,p[1]-7,6,6)){tuer(s);return;}}
#endif
  for(int z=0,zz=ncol[co]+ndyn;z<zz&&!s->dead;z++){int i=z<ncol[co]?lcol[co][z]:ldyn[z-ncol[co]];const Ent*e=&ent[i]; int nr=inr[i],nt=inr[i],nbu=inr2[i],bit=inr[i]; float DX=0,DY=0; switch(e->t){
    case E_PIQ:{ // une pique tous les 4 px : touchee, elle sort 0,4 s apres (des qu'on l'a quittee) et tue si on y revient. On retient par rangee l'intervalle deja touche
      int q=inr[i],d=(int)e->a,mn,mx,N=(int)((d<2?e->w:e->h)/4); if(q>=MQ)break; float QX,QY; if(!suit(s,i,&QX,&QY))break; QX+=e->x;QY+=e->y; float qx=d==2?QX-4:QX,qy=d==0?QY-4:QY,qw=d<2?e->w:4,qh=d<2?4:e->h; if(!rec(l,t,r,b,qx,qy,qw,qh))break;
      if(d==0?s->vy<0:d==1?s->vy>0:d==2?s->vx<0:s->vx>0)break;
      if(d<2){mn=(int)((l-QX)/4);mx=(int)((r-QX)/4);}else{mn=(int)((t-QY)/4);mx=(int)((b-QY)/4);} if(mx<0||mn>=N)break; if(mn<0)mn=0; if(mx>=N)mx=N-1;
      bool suite=s->qi[q]&&s->temps-s->qi[q]<=1; if(!s->qi[q]){s->qvl[q]=mn;s->qvh[q]=mx;s->qt[q]=s->temps;}
      else{ if(!suite){ if(s->qan[q]){if(s->qvl[q]<s->qlo[q])s->qlo[q]=s->qvl[q];if(s->qvh[q]>s->qhi[q])s->qhi[q]=s->qvh[q];}else{s->qlo[q]=s->qvl[q];s->qhi[q]=s->qvh[q];s->qan[q]=true;} s->qvl[q]=mn;s->qvh[q]=mx; }      // nouvelle visite : l'ancienne rejoint les cases deja sorties
        if(s->temps-s->qt[q]>=28)for(int c=mn;c<=mx;c++)if((s->qan[q]&&c>=s->qlo[q]&&c<=s->qhi[q])||(suite&&c>=s->qvl[q]&&c<=s->qvh[q]&&!(c>=s->qa[q]-1&&c<=s->qb[q]+1))){tuer(s);break;}
        if(mn<s->qvl[q])s->qvl[q]=mn; if(mx>s->qvh[q])s->qvh[q]=mx; }
      s->qa[q]=mn;s->qb[q]=mx;s->qi[q]=s->temps>0?s->temps:1;break;}
    case E_SPIKE_U: if(suit(s,i,&DX,&DY)&&rec(l,t,r,b,e->x+DX,e->y+DY-3,e->w,3)&&s->vy>=0&&s->y<=e->y+DY)tuer(s);break;
    case E_SPIKE_D: if(suit(s,i,&DX,&DY)&&rec(l,t,r,b,e->x+DX,e->y+DY,e->w,3)&&s->vy<=0)tuer(s);break;
    case E_SPIKE_L: if(suit(s,i,&DX,&DY)&&rec(l,t,r,b,e->x+DX-3,e->y+DY,3,e->h)&&s->vx>=0)tuer(s);break;
    case E_SPIKE_R: if(suit(s,i,&DX,&DY)&&rec(l,t,r,b,e->x+DX,e->y+DY,3,e->h)&&s->vx<=0)tuer(s);break;
    case E_SPINNER: if(suit(s,i,&DX,&DY)&&(cercle(e->x+DX,e->y+DY,6,l,t,r,b)||rec(l,t,r,b,e->x+DX-8,e->y+DY-3,16,4)))tuer(s);break;
    case E_KILL: if(!(e->c==1&&coupe(s))&&(e->a<=0||s->vy>=0)&&(e->b<=0||s->mort_>>((int)e->b-1)&1)&&rec(l,t,r,b,e->x,e->y,e->w,e->h))tuer(s);break;
    case E_BOUTON: if(!s->porte&&(s->st==PLUME?rec(l,t,r,b,e->x-15,e->y-15,30,30):rec(l,t,r,b,e->x-8,e->y-8,16,16))){s->bou|=1u<<(int)e->c;if(s->bou==(1u<<nbou)-1)s->porte=1;}break;    // la grille s'ouvre quand tous les boutons sont touches
    case E_REFILL: case E_REFILL2:{int i2=nr++,m=e->t==E_REFILL2?2:maxdash; if(s->rt[i2]<=0&&rec(l,t,r,b,e->x-8,e->y-8,16,16)&&(s->dashes<m||s->sta<20)){s->dashes=m;s->sta=110;s->rt[i2]=e->a>0?1e9:2.5f;geler(s,3);}break;}
    case E_TOGGLE:{int i2=nt++; if(s->tcd[i2]<=0&&rec(l,t,r,b,e->x-8,e->y-12,16,24)&&!(e->a>0&&!s->cold)&&!(e->b>0&&s->cold)){s->cold=!s->cold;s->tcd[i2]=1;geler(s,3);}break;}
    case E_ICE: if(s->cold&&rec(l,t,r,b,e->x,e->y,e->w,e->h))tuer(s);break;
    case E_BARRIER: if(!s->cold&&rec(l,t,r,b,e->x,e->y,e->w,e->h))tuer(s);break;
    case E_FIRE: for(int j=0;j<(int)e->a;j++,bit++){float X,Y;feuPlace(s,i,j,&X,&Y); if(s->casse>>bit&1)continue;
        if(!s->cold&&e->w==0){if(cercle(X,Y,6,l,t,r,b))tuer(s);}
        else{if(cercle(X,Y,6,l,t,r,b)&&s->y>Y+3.4f){tuer(s);break;} if(rec(l,t,r,b,X-8,Y-3,16,6)&&s->y>Y+3.4f&&s->y<Y+4.6f&&s->vy>=0){tuer(s);break;} if(rec(l,t,r,b,X-8,Y-3,16,6)&&s->y<=Y+3.4f&&s->vy>=0){s->casse|=1ull<<bit;rebond(s,(int)(Y-2));}}}break;
    case E_BUMPER:{ if(e->w==1){if(cercle(e->x,e->y,15.5f,l,t,r,b))tuer(s);break;} if(fabsf(s->x-e->x)>28||fabsf(s->y-e->y)>32)break; int i2=nr++,ib=nbu++&7; float an=e->b+phB[ib]+s->onde*.0460767f,BX=e->x+3*sinf(an),BY=e->y+2*sinf(an*.5f); if(!cercle(BX,BY,12,l,t,r,b))break; if(!s->cold&&e->a==0){tuer(s);break;} if(s->rt[i2]>0)break; s->rt[i2]=.6f; geler(s,6);
        if(e->w==2){int d0=0;for(int q=0;q<4;q++){float X=s->x-e->x-(q&1?3.2f:-3.2f),Y=s->y-(s->duck?4:6.5f)-e->y-(q&2?2.2f:-2.2f),N=sqrtf(X*X+Y*Y);X/=N;Y/=N;int d=Y<=.62f&&Y>=-.52f?sgn(X):9;if(d==9||(q&&d!=d0)){tuer(s);break;}d0=d;}if(s->dead)break;}   // rebond franc de cote : pareil ou que flotte le rebondisseur
        float vx=s->x-BX,vy=s->y-(s->duck?4:6.5f)-BY,n=sqrtf(vx*vx+vy*vy); if(n<.001f){vx=0;vy=-1;}else{vx/=n;vy/=n;} if(vy<=.65f&&vy>=-.55f){vy=0;vx=sgn(vx);} s->vx=280*vx;s->vy=280*vy; if(s->vy<=50){s->vy=fmn(-150,s->vy);s->autoJump=true;} if(s->vx!=0&&s->aimx*s->vx>0&&s->moveX==sgn(s->vx))s->vx*=1.2f; if(!norefill&&s->dashes<maxdash)s->dashes=maxdash;s->sta=110;s->dashCd=.2f;s->st==LAUNCH?0:changer(s,LAUNCH);break;}
    case E_SPRING_U: if(s->vy>=0&&suit(s,i,&DX,&DY)&&rec(l,t,r,b,e->x+DX-8,e->y+DY-6,16,6)){declenche(s,i);bougeVE(s,(int)(e->y+DY)-6-s->y,false);if(!norefill&&s->dashes<maxdash)s->dashes=maxdash;s->sta=110;if(s->st!=NORMAL)changer(s,NORMAL);s->grace=0;s->varT=.2f;s->autoJump=true;s->autoT=0;s->atk=0;s->slideT=1.2f;s->vx=0;s->varV=s->vy=-185;}break;
    case E_SPRING_L: case E_SPRING_R:{int d=e->t==E_SPRING_L?1:-1; if(!suit(s,i,&DX,&DY))break; float X=(d>0?e->x:e->x-6)+DX; if(rec(l,t,r,b,X,e->y+DY-8,6,16)&&!(fabsf(s->vx)>240&&sgn(s->vx)==d)){declenche(s,i);float dy=e->y+DY-s->y;dy=dy<-4?-4:dy>4?4:dy;bougeV(s,dy,false);bougeH(s,DX+(d>0?e->x+6-(s->x-4):e->x-6-(s->x+4)),false);
        if(!norefill&&s->dashes<maxdash)s->dashes=maxdash;s->sta=110;if(s->st!=NORMAL)changer(s,NORMAL);s->grace=0;s->varT=.2f;s->autoJump=true;s->autoT=0;s->atk=0;s->slideT=1.2f;s->forceX=d;s->forceT=.3f;s->boostT=0;s->vx=240*d;s->varV=s->vy=-140;}break;}
    case E_LAVE: if(b>s->lave-1&&t<s->lave+120)tuer(s);break;
    case E_SANDWICH: if((b>s->lave&&t<s->lave+120)||(b>s->lave-280&&t<s->lave-160))tuer(s);break;
    case E_PLUME:{int i2=nr++; if(s->rt[i2]<=0&&rec(l,t,r,b,e->x-10,e->y-10,20,20)&&!(e->b>0&&!dashAtk(s))){s->rt[i2]=e->a>0?1e9:3;s->sta=110;if(s->st==PLUME)s->volT=2;else changer(s,PLUME);}break;}
    case E_BULLE:{int i2=nr++; if(s->rt[i2]<=0&&cercle(e->x,e->y+2,10,l,t,r,b)){s->rt[i2]=1e9;s->bul=i2+1;s->bulE=i;s->bulT=0;if(s->dashes<maxdash)s->dashes=maxdash;s->sta=110;changer(s,BULLE);s->vx=s->vy=0;}break;}
    case E_POUSSIERE:{float X,Y;poussiere(s,e,&X,&Y);if(e->a>=3){float DX,DY;if(suit(s,i,&DX,&DY)){X+=DX;Y+=DY;}}if(cercle(X,Y,6,l,t,r,b)||rec(l,t,r,b,X-8,Y-3,16,4))tuer(s);break;}
    case E_VENT: if(rec(s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s),e->x,e->y,e->w,e->h)){if(e->b!=1)s->ventB=e->a;if(e->b)s->ventYB=e->b==2?0:e->a;}break;
    case E_NEIGE: if(!s->nE&&rec(s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s),e->x,e->y,e->w,e->h))s->nE=1;break;
    case E_POISSON:{ Pois*p=&s->po[(int)e->b]; if(p->st==2||p->ne>0||fabsf(s->x-p->x)>14||fabsf(s->y-p->y)>24||!rec(l,t,r,b,poX(p,e)-7,poY(p,e)-7,14,12))break;
      if(p->nh<=0){if(b>p->ly+3)poissonExplose(s,p,true);else{rebondF(s,poY(p,e)-5);p->hs=200;p->hx=0;p->st=1;p->ph=0;p->x=p->ax;p->ax=poX(p,e);p->ay=poY(p,e);}} p->nh=6;break;}
    case E_OSHIRO: if(!s->oE&&rec(s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s),e->x,e->y,e->w,e->h)){s->oE=5;s->oA=e->a;s->oN=0;s->ox=RX-32;s->oOff=-48;s->oAp=100;s->oy=s->y-(s->duck?3:5.5f);s->camx=cible_camx(s);}break;
    case E_ELAN:{ // Badeline : elle l'attrape (12 images), attend, et la lance vers le haut ; puis elle part au noeud suivant (320 px/s)
      if(e->n==0){if(s->im>=ATTENDRE&&cercle(e->x,e->y,16,l,t,r,b))GAGNE(s);break;}      // sans noeud suivant, c'est le grand envol : il l'emmene seul jusqu'a la salle d'apres
      if(s->elI>e->n-1)break; float X=s->elI?e->nx[s->elI-1]:e->x,Y=s->elI?e->ny[s->elI-1]:e->y; if(s->elW>0){s->elW--;break;} if(e->a>0&&s->st!=ELAN&&s->elI<e->n&&s->x-X>=100){s->elI++;s->elW=(short)(fmn(3,hypotf(e->nx[s->elI-1]-X,e->ny[s->elI-1]-Y)/320)*60)+1;break;}      // depassee de 100 px : Badeline va d'elle-meme au noeud suivant
      if(s->st==ELAN||!cercle(X,Y,16,l,t,r,b))break;
      s->elB=e->b>0; if(e->b>0)s->rx=s->ry=0; s->elI++;s->elS=0;s->elT=e->b>0;s->elX=s->x+s->rx;s->elY=s->y+s->ry;s->aprX=X;s->dashes=maxdash>1?1:maxdash;s->sta=110;changer(s,ELAN);s->vx=s->vy=0;s->elW=26+(short)(fmn(3,hypotf(e->nx[s->elI-1]-X,e->ny[s->elI-1]-Y)/320)*60);s->elC=Y;break;}
    case E_BUT: if(envol&&s->fuite&&e->w==14&&e->h==14&&!(s->casse>>63)){float Y=e->y-monteeF(s->fuite); if(rec(l,t,r,b,e->x,Y,e->w,e->h)){if(e->b==4)s->casse|=1ull<<63;else if(s->im>=ATTENDRE&&s->dashes>=(int)e->c)s->won=true;}break;} if(e->b==4){if(rec(l,t,r,b,e->x,e->y,e->w,e->h)){if(ailee&&!(s->casse>>63))s->dashes=maxdash;s->casse|=1ull<<63;}break;} if(s->im<ATTENDRE||(e->n>0&&!s->tient)||(nMBUT&&!medBut(s))||(KEVMAX&&!kevAvant(s)))break; if((e->b<=0||(e->b==1&&s->st==BULLE)||(e->b==2&&s->st==CLIMB)||((e->b==3||(e->b==5&&(s->casse>>63)&&!champ(l,t,r,b)&&sol_sur(s)))&&s->ground&&s->st==NORMAL&&fabsf(s->vx)<100)||(e->b==11&&s->kcy<0&&enColonne(s))||(e->b==15&&s->ground&&s->kcx==0&&s->kcy==0)||(e->b==12&&s->kcy>0&&enColonne(s))||(e->b==13&&s->kcx>0)||(e->b==14&&s->kcx<0)||(e->b==6&&coupe(s))||(e->b==7&&s->vy<=-100&&s->st==NORMAL))&&s->dashes>=(int)e->c%10&&__builtin_popcount(s->bou)>=(int)e->c/10&&(e->a>=0||fabsf(s->vx)>=-e->a)&&rec(l,t,r,b,e->x,e->y,e->w,e->h)){if(e->a>0&&!dashAtk(s))tuer(s);else s->won=true;}break;     // un coeur se casse en dash
    default:break;}}}
// ---- l'oiseau-catapulte (fin de Farewell) : il l'attrape, prend son elan (temps ralenti a 80 %), la lance a 380, puis vole jusqu'au perchoir suivant
int noi,ioi[8];
static void courbe(Etat*s,float bx,float by,float cx,float cy){ float ax=s->oi.x,ay=s->oi.y,L=0,px=ax,py=ay; s->oi.ax=ax;s->oi.ay=ay;s->oi.bx=bx;s->oi.by=by;s->oi.cx=cx;s->oi.cy=cy;
  for(int i=1;i<=32;i++){float t=i/32.f,u=1-t,x=u*u*ax+2*u*t*bx+t*t*cx,y=u*u*ay+2*u*t*by+t*t*cy;L+=sqrtf((x-px)*(x-px)+(y-py)*(y-py));px=x;py=y;} s->oi.dur=L/500; }
static void surCourbe(Etat*s){float t=s->oi.t,u=1-t; s->oi.x=floorf(u*u*s->oi.ax+2*u*t*s->oi.bx+t*t*s->oi.cx);s->oi.y=floorf(u*u*s->oi.ay+2*u*t*s->oi.by+t*t*s->oi.cy);}
// les eclairs qui font l'aller-retour entre deux points
int nec,iec[128]; float ECLAIR0=59;
void eclairOu(const Etat*s,const Ent*e,float*X,float*Y){ float N=ceilf(e->a*60-.01f),H=N+2,f=s->hor+ECLAIR0; int d=(int)floorf(f/H); float r=f-d*H,u=(r-1)/N; u=u<0?0:u>1?1:u; u=.5f-.5f*cosf(3.1415927f*u); if(d&1)u=1-u; *X=e->x+(e->nx[0]-e->x)*u;*Y=e->y+(e->ny[0]-e->y)*u; }
static bool eclairTouche(const Etat*s){ int h=hautde(s); for(int i=0;i<nec;i++){const Ent*e=&ent[iec[i]]; float X,Y;eclairOu(s,e,&X,&Y); if(rec(s->x-4,s->y-h,s->x+4,s->y-2,X+1,Y+1,e->w-2,e->h-2))return true;} return false;}
static bool oiTouche(const Etat*s){ if(!noi||s->oi.st!=0||s->st==FRONDE)return false; int h=hautde(s); float l=s->x-4,r=s->x+4,t=s->y-h,b=s->y-(s->duck?2:s->hb?2:2); return cercle(s->oi.x,s->oi.y,16,l,t,r,b);}
static void oiAttrape(Etat*s){ s->oi.vx=s->vx*.4f;s->oi.vy=120;s->oi.tx=s->oi.ty=0;s->oi.ac=1000;s->oi.st=1;s->oi.ph=1; changer(s,FRONDE); s->vx=s->vy=0; if(s->dashes<maxdash)s->dashes=maxdash; s->sta=110; lacher(s,0);}
static void oiSuite(Etat*s){ const Ent*e=&ent[ioi[s->oi.seg]]; int n=s->oi.nd;      // il suit ses points deux par deux, puis va au perchoir suivant
  if(n<e->n-1){courbe(s,e->nx[n],e->ny[n],e->nx[n+1],e->ny[n+1]);s->oi.ph=6;return;}
  if(s->oi.seg+1<noi){s->oi.seg++;const Ent*f=&ent[ioi[s->oi.seg]];courbe(s,e->nx[e->n-1],e->ny[e->n-1],f->nx[0],f->ny[0]);s->oi.ph=9;return;}
  s->oi.seg++;s->oi.st=3;s->oi.ph=0;}
static void oiseau(Etat*s){ int p=s->oi.ph; float FX=380,FY=-100;
  if(p==1){s->taux=.8f; if(s->oi.vx==0&&s->oi.vy==0){s->oi.vx=-140;s->oi.vy=140;s->oi.tx=s->oi.ty=0;s->oi.ac=1400;s->oi.at=.1f;s->oi.ph=2;}}
  else if(p==2){if(s->oi.at>0)s->oi.at-=DT;else{geler(s,3);s->oi.tx=FX;s->oi.ty=FY;s->oi.ac=6000;s->oi.at=.1f;s->oi.ph=3;}}
  else if(p==3){if(s->oi.at>0)s->oi.at-=DT;else{s->taux=1; if(s->st==FRONDE)changer(s,NORMAL); s->autoJump=true;s->forceX=1;s->forceT=.2f;s->vx=FX;s->vy=FY;s->varT=.2f;s->varV=FY;s->launched=true; s->oi.tx=s->oi.ty=0;s->oi.ac=4000;s->oi.at=.3f;s->oi.ph=4;}}
  else if(p==4){if(s->oi.at>0)s->oi.at-=DT;else s->oi.ph=5;}
  else if(p==5){s->oi.st=2;s->oi.nd=1;oiSuite(s);}
  else if(p==6||p==9){s->oi.t=.016f;surCourbe(s);s->oi.ph++;}
  else if(p==7||p==10){s->oi.t+=DT/s->oi.dur;if(s->oi.t<=1)surCourbe(s);else{s->oi.x=s->oi.cx;s->oi.y=s->oi.cy;s->oi.ph++;}}
  else if(p==8){s->oi.nd+=2;oiSuite(s);}
  else if(p==11){s->oi.st=0;s->oi.ph=0;}
  if(s->oi.st==0&&s->x-s->oi.x>=100){s->oi.st=2;s->oi.ph=5;}
  else if(s->oi.st==1){ if(s->oi.ac>0){float dx=s->oi.tx-s->oi.vx,dy=s->oi.ty-s->oi.vy,n=sqrtf(dx*dx+dy*dy),q=s->oi.ac*DT; if(n<=q||n==0){s->oi.vx=s->oi.tx;s->oi.vy=s->oi.ty;}else{s->oi.vx+=dx/n*q;s->oi.vy+=dy/n*q;}} s->oi.x+=s->oi.vx*DT;s->oi.y+=s->oi.vy*DT;}}
static void joueuse(Etat*s,int k){
  if(s->neuve&&(s->vx!=0||s->vy!=0))s->neuve=false;
  int mx=(k&KR?1:0)-(k&KL?1:0),my=(k&KD?1:0)-(k&KU?1:0);
  if(s->vy>=0&&s->st!=REVE)s->ground=sol(s,0,1)||jt_dehors(s,1);else s->ground=false;
  if(s->wallDir){s->slideT=fmx(s->slideT-DT,0);s->wallDir=0;}
  // (le bonus de "saut de mur neutre" regarde la direction de l'image d'avant)
  if(s->boostT>0&&((s->boostT-=DT),true)&&s->moveX==s->wallBoostDir){s->vx=130*s->moveX;s->sta+=27.5f;s->boostT=0;}
  if(s->ground&&s->st!=CLIMB){s->autoJump=false;s->sta=110;s->slideT=1.2f;}
  if(s->atk>0)s->atk-=DT;
  if(s->gbT>0)s->gbT-=DT; if(s->minH>0)s->minH-=DT;
  if(s->ground)s->grace=.1f;else if(s->grace>0)s->grace-=DT;
  if(s->dashCd>0)s->dashCd-=DT;
  if(s->refCd>0)s->refCd-=DT;else if(!norefill&&s->st==NAGE)s->dashes=s->dashes<maxdash?maxdash:s->dashes;else if(!norefill&&s->ground&&s->dashes<maxdash&&!dans_pics(s))s->dashes=maxdash;
  if(s->varT>0)s->varT-=DT;
  if(s->autoT>0){if(s->autoJump){s->autoT-=DT;if(s->autoT<=0)s->autoJump=false;}else s->autoT=0;}
  if(s->forceT>0){s->forceT-=DT;s->moveX=s->forceX;}else{s->moveX=mx;s->hopSolid=0;}
  if(s->hopSolid){int X,Y;if(!rebordOu(s,&X,&Y))s->hopSolid=0;else if(X!=s->hsx||Y!=s->hsy){int a=X-s->hsx,b=Y-s->hsy;s->hsx=X;s->hsy=Y;if(a)bougeHE(s,a,false);if(b)bougeVE(s,b,false);}}      // passee par-dessus un rebord, elle suit encore ce bloc pendant 0,2 s
  if(s->moveX&&s->st!=CLIMB&&s->st!=PRISE)s->face=s->moveX;
  if(!mx&&!my){s->aimx=s->face;s->aimy=0;}else if(mx&&my){s->aimx=mx*.70710677f;s->aimy=my*.70710677f;}else{s->aimx=mx;s->aimy=my;}
  if(s->retT>0){if(sgn(s->vx)==-sgn(s->retV))s->retT=0;else if(!sol(s,sgn(s->retV),0)){s->vx=s->retV;s->retT=0;}else s->retT-=DT;}
  if(s->hopWait){if(sgn(s->vx)==-s->hopWait||s->vy>0)s->hopWait=0;else if(!sol(s,s->hopWait,0)){s->vx=s->hopV;s->hopWait=0;}}
  if(ailee&&!(s->casse>>63))s->dashes=0;
  int st=s->st,n; 
  if(st==NORMAL)n=majNormal(s,k,my);else if(st==CLIMB)n=majGrimpe(s,k,my);else if(st==DASH)n=majDash(s,k);else if(st==PLUME)n=majPlume(s,k,mx,my);else if(st==REVE)n=majReve(s,k);else if(st==BULLE)n=majBulle(s,mx,my);else if(st==ROUGE)n=majRouge(s,k);else if(st==ECRASE)n=majEcrase(s,k);else if(st==NAGE)n=majNage(s,k);else if(st==PRISE)n=PRISE;
  else if(st==FRONDE){n=FRONDE;float X=s->x+s->rx,Y=s->y+s->ry;bougeH(s,app(X,s->oi.x,250*DT)-X,false);bougeV(s,app(Y,s->oi.y+8+(s->duck?6:11),250*DT)-Y,false);}
  else if(st==ELAN){ n=ELAN; if(s->duck&&peut_debout(s))s->duck=false; /* prise par l'orbe, elle se releve */ int j=++s->elT; float vj=s->varT>0&&(k&KJ)?s->varV:0; if(!(k&KJ))s->varT=0; s->vx=0;s->vy=0; int c=sgn(s->x-s->aprX); if(j==1||!s->elS)s->elS=c?c:-1; 
    if(j<=12){float p=(j-1)/12.f,X=s->elX+(s->aprX+4*s->elS-s->elX)*p,Y=s->elY+(s->elC-3-s->elY)*p; bougeH(s,X-(s->x+s->rx),false);bougeV(s,Y-(s->y+s->ry),false);} else {if(vj)bougeV(s,vj*DT,false); if(j==20)bougeV(s,5,false);} 
    if(j>=27){s->vy=-330; if(s->elB)s->elB=2;s->autoJump=true;s->autoT=0;if(s->dashes<maxdash)s->dashes=maxdash;s->sta=110;s->dashCd=.2f;s->apr=true;n=LAUNCH;} }
  else{ // projetee par une boule
    if(s->apr&&s->st==LAUNCH){float d=s->aprX-(s->x+s->rx),m=60*DT;bougeH(s,fabsf(d)<=m?d:d>0?m:-m,false);}
    n=LAUNCH; if(peutDash(s))n=lancerDash(s);else if(nme&&(k&KG)&&s->sta>=20&&!s->duck&&prendre(s))n=PRISE; /* meme deja en main, elle la reprend */ else{ if((k&KG)&&s->sta>=20&&!s->duck&&s->vy>=0&&sgn(s->vx)!=-s->face&&grimpe(s,s->face,0))n=CLIMB;
      else{s->vy=app(s->vy,160,900*(s->vy<0?.5f:.25f)*DT);s->vx=app(s->vx,0,200*DT);if(s->vx*s->vx+s->vy*s->vy<220*220)n=NORMAL;}}}
  if(n!=s->st)changer(s,n);
  if(s->st==PRISE){if(++s->pkN==1){s->pvx=s->vx;s->pvy=s->vy;s->pvT=s->varT;s->vx=s->vy=0;}else if(s->pkN>=13)finPrise(s,my);}
  if(s->st==BULLE&&s->bulT>=17){s->demo=false;changer(s,ent[s->bulE].a>0?ROUGE:DASH);}else if(s->st==DASH||s->st==ROUGE)routineDash(s);else if(s->st==PLUME)routinePlume(s,mx,my);
  s->lcx=s->lcy=0; if(s->liftT>0){s->liftT-=DT;if(s->liftT<=0)s->llx=s->lly=0;}
  if(!s->ground&&s->vy<=0&&(s->st!=CLIMB||s->lastClimb==-1)&&jt_dedans(s)){PLEIN=true;bool pd=pics_dash(s,0,-2);PLEIN=false;if(!pd)bougeV(s,-40*DT,false);}
  if(!s->ground&&dashAtk(s)&&s->ddy==0){if((sol(s,0,3)||jt_dehors(s,3))&&!pics_dash(s,0,3))bougeVE(s,3,false);}
  if(s->vy>0&&s->duck&&peut_debout(s)&&!s->ground&&s->grace<=0)s->duck=false;
  if(s->elB==2)s->elB=0;      // en Farewell, l'elan de Badeline n'agit qu'a l'image suivante
  else{if(s->st!=REVE)bougeH(s,s->vx*DT,true); if(s->st!=REVE)bougeV(s,s->vy*DT,true);}
  for(int z=0;z<nsol;z++){const Ent*e=&ent[isol[z]]; if(e->t!=E_SOLID||e->b>=0)continue; if(e->b<-1){if(e->b==-3&&s->miS[(int)e->c]==4&&++s->miT[(int)e->c]>=24)s->miS[(int)e->c]=5;continue;} int c=(int)e->c,h_=hautde(s),b_=basde(s);   // 0,2 s puis jusqu'a 0,4 s tant qu'elle est dessus ; 1 s si elle s'y accroche ; revient au bout de 2 s
    bool su=s->vy>=0&&rec(s->x-4,s->y-h_+1,s->x+4,s->y-b_+1,e->x,e->y,e->w,e->h),ac=s->st==CLIMB&&rec(s->x+s->face-4,s->y-h_,s->x+s->face+4,s->y-b_,e->x,e->y,e->w,e->h);
    switch(s->miS[c]){case 0:if(su){s->miS[c]=1;s->miT[c]=0;}else if(ac){s->miS[c]=2;s->miT[c]=0;}break; case 1:if(++s->miT[c]>=36||(s->miT[c]>=12&&!su)){s->miS[c]=3;s->miT[c]=0;}break; case 2:if(++s->miT[c]>=60){s->miS[c]=3;s->miT[c]=0;}break;
      default:if(++s->miT[c]>=120&&!rec(s->x-4,s->y-h_,s->x+4,s->y-b_,e->x,e->y,e->w,e->h))s->miS[c]=0;}}
  s->cam+=(cible_cam(s)-s->cam)*(1-powf(.01f,DT)); if(s->oE||aNeige)s->camx+=(cible_camx(s)-s->camx)*(1-powf(.01f,DT));
  contacts(s); if(s->dead||s->won)return; if(nec&&!coupe(s)&&eclairTouche(s)){tuer(s);return;} if(noi&&oiTouche(s))oiAttrape(s); if(s->nE&&neigeTouche(s))return;
  if(neau){ if(s->st==NAGE&&s->vy<0&&s->vy>=-60){while(!NAGER(s)){s->vy=0;int y0=s->y;bougeVE(s,1,false);if(s->y==y0)break;}}
    else if(s->st==NORMAL&&NAGER(s))changer(s,NAGE);
    else if(s->st==CLIMB&&NAGER(s)){bool haut=true;for(int i=0;i<neau;i++)if(rec(s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s),eaux[i][0],eaux[i][1],eaux[i][2],eaux[i][3])){haut=s->y-(hautde(s)+basde(s))/2.f<eaux[i][1]+eaux[i][3]/2;break;}
      if(haut){while(NAGER(s)){int y0=s->y;bougeVE(s,-1,false);if(s->y==y0)break;}if(NAGER(s))changer(s,NAGE);}else changer(s,NAGE);}}
  // les bords de la salle
  #define AILLEURS(X,Y) ({bool z=false;for(int i=0;i<nv;i++)if((X)>=vo[i][0]&&(X)<vo[i][0]+vo[i][2]&&(Y)>=vo[i][1]&&(Y)<vo[i][1]+vo[i][3])z=true;z;})
  #define VERS(X,Y) (!INTERM&&(X)>=TX&&(X)<TX+TW&&(Y)>=TY&&(Y)<TY+TH)
  float cy=s->y-(hautde(s)+basde(s))*.5f;
  if(s->x+4>RX+RW){if(VERS(s->x+12,cy)){GAGNE(s);}else if(AILLEURS(s->x+12,cy)){tuer(s);}else{s->x=RX+RW-4;s->vx=0;s->rx=0;}}
  else if(s->x-4<RX){if(VERS(s->x-12,cy)){GAGNE(s);}else if(AILLEURS(s->x-12,cy)){tuer(s);}else{s->x=RX+4;s->vx=0;s->rx=0;}}
  else if(cy<RY){if(VERS(s->x,cy-12)){GAGNE(s);}else if(AILLEURS(s->x,cy-12)){tuer(s);}else if(s->y-hautde(s)<RY-24){s->y=RY-24+hautde(s);s->vy=0;s->ry=0;}}
  else if(s->y>RY+RH&&VERS(s->x,cy+12)){GAGNE(s);}
  else if(s->y>RY+RH&&AILLEURS(s->x,cy+12)){tuer(s);}
  else if(s->y-hautde(s)>RY+RH)tuer(s);
}
static bool monte(const Etat*s,const Bloc*B,const Ent*e){int h=hautde(s),dx=0,dy=1; if(s->st==CLIMB){dx=s->face;dy=0;}else if(s->trig){dx=s->trig;dy=0;} return rec(s->x+dx-4,s->y+dy-h,s->x+dx+4,s->y+dy-basde(s),B->x,B->y,e->w,e->h);}
static _Thread_local bool PASN; static _Thread_local float PASX,PASY; static void blocVers(Etat*s,int i,float nx,float ny,float lx,float ly){ // le bloc bouge et emporte (ou pousse) Madeline
  Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; float mvx=nx-(B->x+B->mx),mvy=ny-(B->y+B->my); if(PASN){mvx=PASX;mvy=PASY;PASN=false;} /* le pas exact : autour de 10000 la difference perd ses decimales */ int h=hautde(s);
  B->lx=lx; B->ly=0; B->mx+=mvx;int n=(int)rintf(B->mx); if(n){B->mx-=n;bool r=monte(s,B,e);if(!r&&KMX==sgn(n)&&sgn(s->vx)==sgn(n)&&rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x+n,B->y-1,e->w,e->h))bougeV(s,1,false);float R=B->x+e->w,L=B->x;B->x+=n; if(B->col){
      if(rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x,B->y,e->w,e->h)){int m=n<=0?n-(int)(s->x+4-L):n-(int)(s->x-4-R);B->col=false;bool bl=bougeHE(s,m,false);metlift(s,B->lx,B->ly);B->col=true;if(bl)tuer(s);}
      else if(r){B->col=false;bougeHE(s,n,false);metlift(s,B->lx,B->ly);B->col=true;}}}
  B->ly=ly; B->my+=mvy;n=(int)rintf(B->my); if(n){B->my-=n;bool r=monte(s,B,e);float T=B->y,Bo=B->y+e->h;B->y+=n; if(B->col){
      if(rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x,B->y,e->w,e->h)){int m=n<=0?n-(int)(s->y-T):n-(int)(s->y-h-Bo);B->col=false;bool bl=bougeVE(s,m,false);metlift(s,B->lx,B->ly);B->col=true;if(bl)tuer(s);}
      else if(r){B->col=false;bougeVE(s,n,false);metlift(s,B->lx,B->ly);B->col=true;}}}}
static inline bool monte_jt(const Etat*s,const Ent*e);
static bool lunSur(const Etat*s,int i,int ox,int oy){Bloc B={.x=ent[i].x+ox,.y=ent[i].y+oy};return monte(s,&B,&ent[i]);}
static bool medSur(const Med*m,const Ent*e,float X,float Y){return !m->mort&&!m->bub&&rec(m->x-4,m->y-9,m->x+4,m->y+1,X,Y,e->w,e->t==E_JT?5:e->h)&&(e->t!=E_JT||m->y<=Y);}
static void luneMed(Etat*s,int i,float X,float Y,int nx,int ny,float lx,float ly){const Ent*e=&ent[i]; for(int z=0;z<nme;z++){Med*m=&s->me[z]; if(m->mort||m->bub||s->tient==z+1)continue; for(int p=0;p<2;p++){int n=p?nx:ny; if(!n)continue; float X0=X,Y0=p?Y+ny:Y,X1=p?X0+nx:X0,Y1=p?Y0:Y0+ny; bool r=medSur(m,e,X0,Y0); LUH=i;
      if(e->t!=E_JT&&rec(m->x-4,m->y-10,m->x+4,m->y,X1,Y1,e->w,e->h)){if(p)meH(s,m,nx<0?X1-(m->x+4):X1+e->w-(m->x-4),false);else meV(s,m,ny<0?Y1-m->y:Y1+e->h-(m->y-10),false);}
      else if(r){if(p)meH(s,m,n,false);else meV(s,m,n,false);} else{LUH=-1;continue;} LUH=-1; if(e->t!=E_JT||!p){m->lx=p?lx:0;m->ly=ly;m->lt=.16f;if(m->lx==0&&m->ly==0)m->lt=0;}}}}
static void lunePas(Etat*s,int g,int i,int nx,int ny,float lx,float ly){ if(nme)luneMed(s,i,ent[i].x+LUX,ent[i].y+LUY,nx,ny,lx,ly);const Ent*e=&ent[i];int h=hautde(s),b=basde(s);float X=e->x+LUX,Y=e->y+LUY;     // un bloc du groupe : d'abord la hauteur, puis le cote
  if(e->t==E_JT){ if(ny){bool r=monte_jt(s,e),av=jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-b);LUH=i; if(r){bougeVE(s,ny,false);metlift(s,0,ly);}else if(ny<0&&!av&&s->vy>=0&&rec(s->x-4,s->y-h,s->x+4,s->y-b,X,Y+ny,e->w,5)){bougeVE(s,(int)(Y+ny)-s->y,false);metlift(s,0,ly);}LUH=-1;}
    if(nx){int sx=LUX,sy=LUY;LUY+=ny;bool r=monte_jt(s,e);LUX=sx;LUY=sy;if(r){LUH=i;bougeHE(s,nx,false);LUH=-1;}} LUF[i]=1;return;}      // de cote, une plateforme fine ne transmet pas son elan
  if(ny){bool r=lunSur(s,i,LUX,LUY);LUH=i; if(rec(s->x-4,s->y-h,s->x+4,s->y-b,X,Y+ny,e->w,e->h)){int m=ny<0?(int)(Y+ny)-s->y:(int)(Y+ny+e->h)-(s->y-h);bool bl=bougeVE(s,m,false);metlift(s,0,ly);if(bl)tuer(s);}else if(r){bougeVE(s,ny,false);metlift(s,0,ly);}LUH=-1;}
  Y+=ny;
  if(nx){bool r=lunSur(s,i,LUX,LUY+ny); if(!r&&KMX==sgn(nx)&&sgn(s->vx)==sgn(nx)&&rec(s->x-4,s->y-h,s->x+4,s->y-b,X+nx,Y-1,e->w,e->h))bougeV(s,1,false); LUH=i;
    if(rec(s->x-4,s->y-h,s->x+4,s->y-b,X+nx,Y,e->w,e->h)){int m=nx<0?(int)(X+nx)-(s->x+4):(int)(X+nx+e->w)-(s->x-4);bool bl=bougeHE(s,m,false);metlift(s,lx,ly);if(bl)tuer(s);}else if(r){bougeHE(s,nx,false);metlift(s,lx,ly);}LUH=-1;}
  LUF[i]=1;}
static void lunes(Etat*s){ int LO=nme?220:60; for(int g=0;g<nlu;g++){Lune*L=&s->lu[g]; const float*C=lub[g]; float si=luPh[g]+s->hor*.0166667f;
    if(L->yL==0&&L->dE==0&&L->sT<=0&&(s->x+LO<C[0]||s->x-LO>C[2]||s->y+LO<C[1]||s->y-LO>C[3])){L->loin=1;continue;}      // loin d'elle : on calculera sa place quand elle approchera
    if(L->loin){L->loin=0;L->ex=0;L->ey=4*sinf(si-s->taux*.0166667f);L->ox=0;L->oy=(short)rintf(L->ey);}
    int n=nlum[g]; const short*M=lum[g]; bool R[120],r=false; bool pres=nme||s->x+14>C[0]&&s->x-14<C[2]&&s->y+20>C[1]&&s->y-34<C[3];
    for(int j=0;j<n;j++){const Ent*e=&ent[M[j]];R[j]=pres&&(e->t==E_JT?monte_jt(s,e):lunSur(s,M[j],L->ox,L->oy));r|=R[j]; for(int z=0;z<nme&&!R[j];z++)if(s->tient!=z+1&&medSur(&s->me[z],e,e->x+L->ox,e->y+L->oy))R[j]=true;}
    if(r)L->sT=.3f;else if(L->sT>0)L->sT-=DT; L->yL=app(L->yL,L->sT>0?1:0,DT); L->dE=app(L->dE,0,DT*1.5f); float q=L->dE*L->dE,y=(q<=.5f?q*2:1-(q-.5f)*2)*8,ey=(L->yL>0?12*(.5f-.5f*cosf(3.14159265f*L->yL)):0)+4*sinf(si)+y*L->dy,ex=y*L->dx;
    int nx=(int)rintf(ex-L->ox),ny=(int)rintf(ey-L->oy); float lx=(ex-L->ex)/DT,ly=(ey-L->ey)/DT; L->ex=ex;L->ey=ey; if(!nx&&!ny)continue; if(!pres){L->ox+=nx;L->oy+=ny;continue;}
    LUG=g;LUX=L->ox;LUY=L->oy;memset(LUF,0,nent);L->ox+=nx;L->oy+=ny; for(int p=0;p<2&&!s->dead;p++)for(int j=0;j<n&&!s->dead;j++)if(R[j]==!p)lunePas(s,g,M[j],nx,ny,lx,ly); LUG=-1;}}
static bool dessus(const Etat*s,const Bloc*B,const Ent*e){int h=hautde(s);
  if(s->vy>=0&&rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x,B->y-1,e->w,e->h))return true;
  if(s->st==CLIMB&&s->face==-1&&rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x+1,B->y,e->w,e->h))return true;
  if(s->st==CLIMB&&s->face==1&&rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),B->x-1,B->y,e->w,e->h))return true; return false;}
static void vers(float ax,float ay,float bx,float by,float d,float*X,float*Y){float dx=bx-ax,dy=by-ay,n=sqrtf(dx*dx+dy*dy);if(n<=d||n==0){*X=bx;*Y=by;}else{*X=ax+dx/n*d;*Y=ay+dy/n*d;}}
static void norme(float x,float y,float l,float*X,float*Y){float n=sqrtf(x*x+y*y);if(n==0){*X=*Y=0;}else{*X=x/n*l;*Y=y/n*l;}}
static inline bool monte_jt(const Etat*s,const Ent*e);
static bool sol_sur(const Etat*s){int l=s->x-4,r=s->x+4,b=s->y; if(tuiles(l,b,r,b+1))return true; for(int i=0;i<nsol;i++){const Ent*e=&ent[isol[i]]; if(((e->t==E_SOLID&&e->b>=0)||e->t==E_DASHBLOC)&&rec(l,b,r,b+1,e->x,e->y,e->w,e->h))return true;} for(int i=0;i<njt;i++){const Ent*e=&ent[ijt[i]]; if(e->a<=0&&monte_jt(s,e))return true;} return false;}   // une fraise ne se valide que sur un sol qui ne bouge pas et ne s'effrite pas
static inline bool monte_jt(const Etat*s,const Ent*e){int h=hautde(s),b=basde(s); return s->st!=CLIMB&&s->st!=REVE&&s->vy>=0&&jtrec(s,e,s->x-4,s->y+1-h,s->x+4,s->y+1-b)&&!jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-b);}
static void platVers(Etat*s,int k,float nx,float ny,bool force,float lyv){ Plat*p=&s->p[k];const Ent*e=&ent[ipl[k]]; float dx=nx-(p->x+p->mx),dy=ny-(p->y+p->my),lx=dx/DT,ly=force?lyv:dy/DT; int h=hautde(s),b=basde(s);
  p->mx+=dx;int n=(int)rintf(p->mx); if(n){p->mx-=n;bool r=monte_jt(s,e);p->x+=n;if(r){p->off=true;bougeHE(s,n,false);metlift(s,lx,0);p->off=false;}}
  p->my+=dy;n=(int)rintf(p->my); if(n){p->my-=n;bool r=monte_jt(s,e),av=jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-b);p->y+=n;
    if(r){p->off=true;bougeVE(s,n,false);metlift(s,lx,ly);p->off=false;} else if(n<0&&!av&&jtrec(s,e,s->x-4,s->y-h,s->x+4,s->y-b)){int m=p->y-s->y;p->off=true;bougeVE(s,m,false);metlift(s,lx,ly);p->off=false;}}}
static void plateforme(Etat*s,int k){ Plat*p=&s->p[k];const Ent*e=&ent[ipl[k]];
  if(e->b==1){p->t++; int t=p->t%240; float u=t<=120?t/120.f:(240-t)/120.f,E=.5f-.5f*cosf(3.14159265f*u); platVers(s,k,e->x+(e->nx[0]-e->x)*E,e->y+(e->ny[0]-e->y)*E+p->add,false,0);   // aller-retour en 2 s + 2 s ; elle s'enfonce de 3 pixels sous son poids
    if(monte_jt(s,e)){p->sk=.2f;p->add=app(p->add,3,50*DT);}else if(p->sk>0){p->sk-=DT;p->add=app(p->add,3,50*DT);}else p->add=app(p->add,0,20*DT);return;}
  if(e->b==3){ // elle coule sous son poids, remonte apres
    if(monte_jt(s,e)){p->sk=.1f;p->sp=app(p->sp,s->duck?60:30,400*DT);}else if(p->sk>0){p->sk-=DT;p->sp=app(p->sp,45,600*DT);}else p->sp=app(p->sp,-50,400*DT);
    float ey=p->y+p->my; if(p->sp>0)platVers(s,k,p->x+p->mx,ey+p->sp*DT,true,p->sp);else if(p->sp<0&&ey>e->y)platVers(s,k,p->x+p->mx,app(ey,e->y,-p->sp*DT),false,0); return;}
  if(p->st==2){p->sp=app(p->sp,180,600*DT);float ey=p->y+p->my;platVers(s,k,p->x+p->mx,app(ey,e->y,p->sp*DT),false,0);if(p->y+p->my==e->y){p->st=0;p->sp=0;}return;}     // nuage : il s'enfonce puis la lance
  if(p->st==3){if(--p->t<=0){p->y=e->y;p->my=0;p->sp=0;p->st=0;p->off=false;}return;}     // un nuage rose s'evapore : il revient 2,5 s plus tard
  if(p->st==0){if(monte_jt(s,e)){p->sp=180;p->st=1;}return;}
  if(e->b==4&&!p->off&&!monte_jt(s,e))p->off=true;
  if(p->y>=e->y)p->sp-=1200*DT;else{p->sp+=1200*DT;if(p->sp>=-100){if(monte_jt(s,e))s->vy=-200;if(e->b==4){p->off=true;p->st=3;p->t=150;}else p->st=2;}}
  if(p->off){p->my+=p->sp*DT;int n=(int)rintf(p->my);p->y+=n;p->my-=n;return;}
  platVers(s,k,p->x+p->mx,p->y+p->my+p->sp*DT,true,p->sp<0?-220:p->sp);}
static void zip(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; float DX=e->nx[0]-e->x,DY=e->ny[0]-e->y;   // elle monte dessus : 0,1 s, aller en 0,5 s, pause, retour en 2 s
  #define GLISSE(P) do{float X=e->x+DX*(P),Y=e->y+DY*(P);blocVers(s,i,X,Y,(X-B->x-B->mx)/DT,(Y-B->y-B->my)/DT);}while(0)
  if(B->st==5){if(B->tm>0){B->tm-=DT;return;}B->st=0;}
  switch(B->st){case 0:if(monte(s,B,e)){B->st=1;B->tm=.1f;}break; case 1:if(B->tm>0){B->tm-=DT;break;}B->st=2;B->wind=0;break;
    case 2:B->wind=app(B->wind,1,2*DT);GLISSE(1-cosf(B->wind*1.57079633f));if(B->wind>=1){B->st=3;B->tm=.5f;}break; case 3:if(B->tm>0){B->tm-=DT;break;}B->st=4;B->wind=0;break;
    case 4:B->wind=app(B->wind,1,.5f*DT);GLISSE(cosf(B->wind*1.57079633f));if(B->wind>=1){B->st=5;B->tm=.5f;}break;}}
static void echange(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; float DX=e->nx[0]-e->x,DY=e->ny[0]-e->y,F=360/sqrtf(DX*DX+DY*DY);   // il part a chaque dash, revient au bout de 0,8 s
  if(s->evDash){B->st=1;B->tm=.8f;B->speed=B->wind>=.2f?F:F*(.333f+.667f*B->wind/.2f);}
  if(B->tm>0){B->tm-=DT;if(B->tm<=0){B->st=0;B->speed=0;}}
  B->speed=B->st?app(B->speed,F,F/.2f*DT):app(B->speed,F*.4f,F*.4f/1.5f*DT); float a=B->wind; B->wind=app(B->wind,B->st,B->speed*DT); if(a!=B->wind){float v=B->st?F:B->speed; if(B->wind<a)v=-v; blocVers(s,i,e->x+DX*B->wind,e->y+DY*B->wind,DX*v,DY*v);}}
static bool reveille(const Etat*s,const Bloc*B,const Ent*e){if(e->a>0)return monte(s,B,e); int h=hautde(s); return rec(s->x-4,s->y+1-h,s->x+4,s->y+1-basde(s),B->x,B->y,e->w,e->h);}      // climbFall:false : il ne tombe que si elle est posee dessus, pas si elle s'y accroche
static bool attend_chute(Etat*s,Bloc*B,const Ent*e){ if(reveille(s,B,e))return true; if(!(e->a>0))return false; int h=hautde(s),b=basde(s); return rec(s->x-4,s->y-h,s->x+4,s->y-b,B->x-1,B->y,e->w,e->h)||rec(s->x-4,s->y-h,s->x+4,s->y-b,B->x+1,B->y,e->w,e->h);}
static void chute(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]];   // il tremble 0,2 s, puis jusqu'a 0,4 s de plus tant qu'elle est dessus ou contre, puis il tombe
  #define SOUS(dy) ({B->col=false;bool z=solide_boite(s,B->x,B->y+(dy),B->x+e->w,B->y+e->h+(dy),NULL);B->col=true;z;})
  switch(B->st){case 0:if(reveille(s,B,e)){B->st=1;B->tm=.2f;}break; case 1:if(B->tm>0){B->tm-=DT;break;}B->st=2;B->tm=.4f; /* fall through */
    case 2:if(B->tm>0&&(B->wind==1||attend_chute(s,B,e))){B->tm-=DT;break;}B->st=3;B->speed=0; /* fall through */
    case 3:{B->speed=app(B->speed,160,500*DT); float ny=B->y+B->my+B->speed*DT; int n=(int)rintf(B->my+B->speed*DT); bool bute=false; for(int k=1;k<=n;k++)if(SOUS(k)){float av=B->my+B->speed*DT-n; ny=B->y+k-1+av;bute=true;break;}
      blocVers(s,i,B->x,ny,0,B->speed); if(bute){B->st=4;B->tm=.2f;}else if(B->y>RY+RH+16){B->st=6;B->col=false;} break;}
    case 4:if(B->tm>0){B->tm-=DT;break;} if(tuiles(B->x,B->y+1,B->x+e->w,B->y+e->h+1))B->st=5;else if(!SOUS(1))B->st=3,B->speed=0;break; default:break;}}
static void grilleBouge(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; if(s->porte<=45||B->wind>=1)return;     // 0,7 s apres le dernier bouton elle glisse pendant 2 s, et emporte Madeline
  B->wind=fmn(1,(s->porte-45)/120.f); float u=1-B->wind,f=1-u*u*u,X=e->x+(e->nx[0]-e->x)*f,Y=e->y+(e->ny[0]-e->y)*f; blocVers(s,i,X,Y,(X-B->x-B->mx)/DT,(Y-B->y-B->my)/DT);}
int OA=105,OB=20; static float VX0,VY0; static int VR; int DVR=0;     // le vent de base de la salle ; VR : il souffle VR images sur deux fois VR
static void souffle(Etat*s){ s->wUp=false; if(VR){s->tvent++;s->ventB=((s->tvent+60+DVR)/VR)%2?0:VX0;} float a=s->ventB-s->vent,b=s->ventYB-s->ventY; if(a!=0||b!=0){float n=sqrtf(a*a+b*b),q=1000*DT; if(n<=q){s->vent=s->ventB;s->ventY=s->ventYB;}else{s->vent+=a/n*q;s->ventY+=b/n*q;}}
  if((s->vent==0&&s->ventY==0)||s->neuve||s->abri>0||s->st==DASH||s->st==BULLE)return;     // le vent pousse d'un dixieme de sa force
  if(s->vent!=0&&s->st!=CLIMB){float m=s->vent*.1f*DT; if(!sol(s,-sgn(m)*3,0)){if(s->duck&&s->ground)m=0; float g=RX-(s->x+s->rx-4),d=RX+RW-(s->x+s->rx+4); if(m<g)m=g; if(m>d)m=d; bougeH(s,m,false);}}
  if(s->ventY!=0){float m=s->ventY*.1f*DT; if(s->y<=RY||(s->vy>=0&&(sol(s,0,1)||jt_dehors(s,1))))return; if(s->st==CLIMB){if(m<0||s->noMove>0)return; m*=.4f;} if(m<0)s->wUp=true;      /* un courant ascendant : la meduse la porte vers le haut */ bougeV(s,m,false);}}
static void oshiro(Etat*s){ float cy=s->y-(s->duck?3:5.5f); cy=cy<RY+8?RY+8:cy>RY+RH-8?RY+RH-8:cy; int e=s->oE;     // 4 attend, 1 suit, 2 prend son elan, 3 traverse l'ecran, 5 debut, 6 assomme
  if(e==5){s->oE=4;return;}
  if(e==4){if((s->vx!=0||s->vy!=0)&&s->x>RX+48){s->oE=1;s->oT=0;}else return; e=1; s->oT++;return;}
  if(e==1){s->oOff=app(s->oOff,20,80*DT);s->ox=floorf(s->camx)+s->oOff;s->oAp=app(s->oAp,100,300*DT);s->oy=app(s->oy+4,cy,s->oAp*DT)-4; static const int OW[5]={0,60,120,60,120}; if(++s->oT>=OA+(s->oA?OW[s->oN]:0)){s->oE=2;s->oT=0;if(s->oA)s->oN=(s->oN+1)%5;}return;}      // en face A il attend 1, 2, 3, 2, 3 secondes
  if(e==2){s->oOff=app(s->oOff,0,40*DT);s->ox=floorf(s->camx)+s->oOff;s->oy=app(s->oy+4,cy,30*DT)-4; if(s->oT==0)s->freeze=3; if(++s->oT>=OB){s->oE=3;s->oV=0;}return;}
  if(e==6){s->ox+=100*DT;s->oy+=200*DT;if(s->oy-10>RY+RH+20){s->ox=floorf(s->camx)-48;s->oOff=-48;s->oE=1;s->oT=1;}return;}      // assomme : il tombe hors de l'ecran, puis revient par la gauche
  if(e==3){s->ox+=s->oV*DT;s->oV=app(s->oV,500,2000*DT);if(s->ox>=floorf(s->camx)+320+48){s->ox=floorf(s->camx)-48;s->oOff=-48;s->oE=1;s->oT=1;}}}
static float cmap(float v,float a,float b,float c,float d){float u=(v-a)/(b-a);u=u<0?0:u>1?1:u;return c+(d-c)*u;}
static void ralenti(Etat*s){ s->taux=1; if(s->oE==3&&s->oV>200&&s->ox+3<s->x+4){float a=cmap(s->x-s->ox-3,30,80,.5f,1),b=cmap(fabsf(s->y-(s->duck?3:5.5f)-s->oy-4),32,48,0,1);s->taux=a+(1-a)*b;}}
static bool kevVers(Etat*s,int i,float v){ // il avance ; vrai s'il a bute
  Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; int dx=s->kcx,dy=s->kcy; float m=v*DT; int n=(int)rintf((dx?B->mx*dx:B->my*dy)+m); bool bute=false; B->col=false;
  int k=0; for(k=1;k<=n;k++){bool mur=solide_boite(s,B->x+dx*k,B->y+dy*k,B->x+dx*k+e->w,B->y+dy*k+e->h,NULL)||(dx<0&&B->x-k<RX)||(dx>0&&B->x+e->w+k>RX+RW)||(dy<0&&B->y-k<RY); if(mur){bute=true;break;}} B->col=true;
  if(!bute){blocVers(s,i,B->x+B->mx+dx*m,B->y+B->my+dy*m,dx*v,dy*v);return false;}
  if(k>1)blocVers(s,i,B->x+B->mx+dx*(k-1),B->y+B->my+dy*(k-1),dx*v,dy*v); if(dx)B->mx=0;else B->my=0;
  if((dx<0&&B->x<=RX)||(dx>0&&B->x+e->w>=RX+RW)||(dy<0&&B->y<=RY))return true;
  for(int a=1;a<=4;a++)for(int g=1;g>=-1;g-=2){int ox=dx?dx:a*g,oy=dx?a*g:dy; B->col=false;bool z=solide_boite(s,B->x+ox,B->y+oy,B->x+ox+e->w,B->y+oy+e->h,NULL);B->col=true; if(!z){blocVers(s,i,B->x+B->mx+ox,B->y+B->my+oy,dx*v,dy*v);return false;}} return true;}
static void kevin(Etat*s,int i){ Bloc*B=&s->b[i];   // 0,4 s de colere, il fonce, 0,4 s de pause, puis il revient lentement par le meme chemin
  switch(B->st){case 0:break; case 1:if(B->tm>0){B->tm-=DT;break;}s->kpret=true;B->st=2;B->speed=0;B->wind=0; /* fall through */
    case 2:{const Ent*K=&ent[ibl[i]]; int gx=B->x+s->kcx*256,gy=B->y+s->kcy*256; if(K->b>0&&(B->wind>0||tuiles(gx,gy,gx+K->w,gy+K->h))){B->wind=1;B->speed=app(B->speed,24,125*DT);}else B->speed=app(B->speed,240,500*DT);}      /* option chillout : il freine a 256 px du mur */ {bool z=kevVers(s,i,B->speed); if(B->y>=RY+RH+32){B->st=9;B->col=false;break;} if(z){const Ent*K=&ent[ibl[i]]; for(int k=0;k<nb;k++){Bloc*C=&s->b[k];const Ent*e=&ent[ibl[k]]; if(e->t==E_CHUTE&&C->col&&rec(B->x+s->kcx,B->y+s->kcy,B->x+s->kcx+K->w,B->y+s->kcy+K->h,C->x,C->y,e->w,e->h)){if(C->st<3)C->wind=1; if(C->st==0){C->st=1;C->tm=.2f;}}}      // percute par le gros bloc, un bloc suspendu se decroche 0,6 s apres
      B->st=3;B->tm=.4f;s->kcx=s->kcy=0;}}break;
    case 3:if(B->tm>0){B->tm-=DT;break;}B->speed=0;B->st=4;break;
    case 4:{int n=s->kn-1; if(n<0){B->st=0;break;} B->speed=app(B->speed,60,160*DT); float X=B->x+B->mx,Y=B->y+B->my,nx=s->kdx[n]?app(X,s->kx[n],B->speed*DT):X,ny=s->kdy[n]?app(Y,s->ky[n],B->speed*DT):Y; blocVers(s,i,nx,ny,(nx-X)/DT,(ny-Y)/DT);
      if((!s->kdx[n]||B->x+B->mx==s->kx[n])&&(!s->kdy[n]||B->y+B->my==s->ky[n])){B->speed=0;s->kn--;B->st=5;B->tm=.2f;}break;}
    case 5:if(B->tm>0){B->tm-=DT;break;}B->st=s->kn>0?4:0;break; default:break;}}
static void boite(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; if(B->st==2)return;     // elle flotte (2 s), s'enfonce sous son poids, et recule de 12 pixels quand on la frappe
  B->tm+=3.14159265f*DT*(1-.5f*B->speed); if(B->wind>0){B->wind-=DT;if(B->wind<0)B->wind=0;} float v=cosf(3.14159265f*(1-B->wind))*B->wind*12; B->speed=app(B->speed,monte(s,B,e)?1:0,2*DT);
  float X=e->x+B->dx*v,Y=e->y+B->speed*6+sinf(B->tm)*(4-2*B->speed)+B->dy*v; blocVers(s,i,X,Y,(X-B->x-B->mx)/DT,(Y-B->y-B->my)/DT);}
static int iboi=-1; int laBoite(void){return iboi;} static bool coupe(const Etat*s){return iboi>=0&&s->b[iboi].st==2;}
static void moteur(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]];   // il part 0,2 s apres qu'elle s'y pose ou s'y accroche, accelere jusqu'a 60 (75), et casse 0,15 s apres avoir bute
  int d=(int)e->a,DX=d==0?-1:d==1?1:0,DY=d==2?-1:d==3?1:0; switch(B->st){case 0:if(monte(s,B,e)){B->st=1;B->tm=.2f;}break; case 1:if(B->tm>0){B->tm-=DT;break;}B->st=2;B->tm=.15f;B->speed=0; /* fall through */
    case 2:{B->speed=app(B->speed,e->b>0?75:60,300*DT); float v=B->speed*DT; B->col=false; bool bute=solide_boite(s,B->x+DX,B->y+DY,B->x+DX+e->w,B->y+DY+e->h,NULL);B->col=true;
      if(!bute){PASN=true;PASX=DX*v;PASY=DY*v;blocVers(s,i,B->x+B->mx+DX*v,B->y+B->my+DY*v,DX*B->speed,DY*B->speed);B->tm=.15f;}else{if(B->tm<=0){B->st=3;B->col=false;}B->tm-=DT;} break;} default:break;}}
static void etoile(Etat*s,int i){ Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; if(monte(s,B,e))B->tm=.1f;else if(B->tm>0)B->tm-=DT;    // il s'enfonce de 12 pixels en une seconde sous son poids, puis remonte
  float a=B->wind;B->wind=app(B->wind,B->tm>0?1:0,DT); if(a==B->wind)return; float Y=e->y+12*(.5f-.5f*cosf(3.14159265f*B->wind)); blocVers(s,i,e->x,Y,0,(Y-B->y-B->my)/DT);}
enum {ATTEND,ARME,LANCE,FIN,CASSE};
static void bloc(Etat*s,int i){
  Bloc*B=&s->b[i];const Ent*e=&ent[ibl[i]]; float ex=B->x+B->mx,ey=B->y+B->my,X,Y,lx,ly; float cx=ex+e->w/2-B->mx,cy=ey+e->h/2-B->my,px=s->x,py=s->y-hautde(s)*.5f; bool g=B->wind>0;
  #define VISE() do{if(g){B->dx=0;B->dy=-1;}else norme(px-cx,py-cy,1,&B->dx,&B->dy);}while(0)
  switch(B->st){
   case ATTEND: B->wind=s->cold; g=s->cold; B->speed=app(B->speed,100,400*DT);vers(ex,ey,e->x,e->y,B->speed*DT,&X,&Y);norme(X-ex,Y-ey,B->speed,&lx,&ly);blocVers(s,i,X,Y,lx*.75f,ly);
     if(dessus(s,B,e)){B->speed=80;VISE();B->st=ARME;}break;
   case ARME:{if(dessus(s,B,e))VISE(); B->speed=app(B->speed,g?35:40,600*DT);float f=g?.333f:1,D=g?16:10,vx=e->x-B->dx*D,vy=e->y-B->dy*D;vers(ex,ey,vx,vy,B->speed*f*DT,&X,&Y);norme(X-ex,Y-ey,B->speed*f,&lx,&ly);blocVers(s,i,X,Y,lx*.75f,ly);
     ex=B->x+B->mx-vx;ey=B->y+B->my-vy; if(ex*ex+ey*ey<=2){if(g){B->col=false;B->st=CASSE;B->tm=1.6f;}else B->st=LANCE;B->speed=0;}break;}
   case LANCE:{B->speed=app(B->speed,140,800*DT);float vx=e->x+B->dx*24,vy=e->y+B->dy*24;vers(ex,ey,vx,vy,B->speed*DT,&X,&Y);norme(X-ex,Y-ey,fmn(B->speed*3,200),&lx,&ly);blocVers(s,i,X,Y,lx*.75f,ly);
     bool su=dessus(s,B,e),bout=B->x+B->mx==vx&&B->y+B->my==vy; if(bout&&su){changer(s,NORMAL);s->vx=lx*.75f;s->vy=ly;s->grace=.1f;} if(bout||!su){B->st=FIN;B->tm=.05f;}break;}
   case FIN: B->tm-=DT;if(B->tm<=0){B->col=false;B->st=CASSE;B->tm=1.6f;}break;
   case CASSE: if(B->tm>0){B->tm-=DT;break;} if(!rec(s->x-4,s->y-hautde(s),s->x+4,s->y-basde(s),e->x,e->y,e->w,e->h)){B->x=e->x;B->y=e->y;B->mx=B->my=0;B->col=true;B->st=ATTEND;B->lx=B->ly=0;}break;}}
// l'horloge musicale du jeu : un temps tous les 1/6 s, on change de couleur tous les 8 temps, et chaque pause du jeu (dash, cristal) la fait avancer d'un coup
static void musique(Etat*s,float d){ s->bt+=d; if(s->bt<.16666667f)return; s->bt-=.16666667f; s->bi++; if(s->bi%8==0){s->ci=(s->ci+1)%CN;s->cas=1<<s->ci;}else if((s->bi+1)%8==0)s->cas|=(1<<(4+s->ci))|(1<<(4+(s->ci+1)%CN)); }
static int nrz,rz[8][4]; static void secousses(Etat*s){ int h=hautde(s); for(int i=0;i<nrz;i++){if(s->rub[i])s->rub[i]++;else if(rec(s->x-4,s->y-h,s->x+4,s->y-basde(s),rz[i][0],rz[i][1],rz[i][2],rz[i][3]))s->rub[i]=1;} }      // les murs fissures de Farewell tombent un par un quand elle passe la zone
static void cassettes(Etat*s){ int t=s->cas,t2=s->temps-1; if(CN){if(s->freeze>0)musique(s,s->freeze/60.f);musique(s,.0166667f*CTE);t2=s->cas;} s->cas=t2; for(int i=0;i<nsol;i++){const Ent*e=&ent[isol[i]];if(e->t!=E_CASS)continue;int a,b;bool x=cassette(t,(int)e->a,&a),y=cassette(t2,(int)e->a,&b); if(x==y&&a==b)continue; int h=hautde(s),z=basde(s);
    if(x){if(rec(s->x-4,s->y-h+1,s->x+4,s->y-z+1,e->x,e->y+a,e->w,e->h-a)||(s->st==CLIMB&&rec(s->x+s->face-4,s->y-h,s->x+s->face+4,s->y-z,e->x,e->y+a,e->w,e->h-a)))bougeVE(s,y?b-a:1,false);}
    else if(y){int j=0;while(j<=4&&rec(s->x-4,s->y-j-h,s->x+4,s->y-j-z,e->x,e->y+b,e->w,e->h-b))j++; if(j>4)tuer(s);else{s->y-=j;if(CN&&j)metlift(s,0,-60);}}}}
static void neigeRevient(Etat*s){if(s->x+4<RX+RW-64){s->nC=true;s->nR=0;s->nx=floorf(s->camx)+330;s->nY=s->ny=s->y-(s->duck?3:5.5f);s->nS=0;}else s->nR=.05f;}
static void neige(Etat*s){      // elle traverse l'ecran de droite a gauche a hauteur de Madeline, puis revient ; on peut sauter dessus
  if(s->nE==1){s->nE=2;neigeRevient(s);return;}
  s->nS+=6.2831853f*.5f*DT; s->nx-=200*DT; s->ny=s->nY+4*sinf(s->nS); if(s->nx<floorf(s->camx)-60){s->nR+=DT;if(s->nR>=.8f)neigeRevient(s);}}
static bool neigeTouche(Etat*s){if(s->nE<2||!s->nC)return false; int h=hautde(s);
  if(rec(s->x-4,s->y-h,s->x+4,s->y-2,s->nx-5,s->ny-2,12,9)){tuer(s);return true;}
  if(rec(s->x-4,s->y-h,s->x+4,s->y-2,s->nx-6,s->ny-8,16,6)){s->freeze=6;rebond(s,(int)(s->ny-4));s->nC=false;} return false;}
void pas(Etat*s,int k){s->im++;s->trig=0;if(ailee&&!(s->casse>>63))s->dashes=0;
  if(s->dead||s->won)return; DT=0.0166667f*s->taux; s->temps++; for(int i=0;i<nmo;i++){const Ent*e=&ent[imo[i]];if(!(s->mort_>>i&1)){if(s->y<e->y-32)s->mort_|=1<<i;}else if(s->y-hautde(s)>e->y+64)s->mort_&=~(1<<i);}      /* ces zones ne tuent qu'une fois qu'elle est passee au-dessus */
  if(s->porte&&s->porte<300&&s->freeze<=0)s->porte++;      /* les images figees ne comptent pas */ if((k&KJ)&&!(s->pk&KJ))k|=PJ; if((k&KX)&&!(s->pk&KX))k|=PX; s->pk=k;
  s->bufJ-=DT;if(k&PJ)s->bufJ=.08f;else if(!(k&KJ))s->bufJ=0; s->bufX-=DT;if(k&PX){s->bufX=.08f;s->demo=k&KDM;}else if(!(k&KX))s->bufX=0;
  if(s->freeze>0){s->freeze--;return;} if(s->fuite&&s->fuite<200&&!(s->casse>>63)&&++s->fuite>32){tuer(s);return;}
  if(CAMY){int h=hautde(s); if(s->y-h>CAMY+192)s->y=CAMY-4;else if(s->y<CAMY-4)s->y=CAMY+192+h;}
  if(s->gelR){s->gelR=0;s->freeze=3;} s->fmul=app(s->fmul,s->cold?.5f:1,2*DT);s->feu+=DT*s->fmul; KMX=(k&KR?1:0)-(k&KL?1:0); if(VR||s->ventB!=0||s->vent!=0||s->ventY!=0||s->ventYB!=0)souffle(s); if(npo)poissons(s);      /* comme le jeu : le vent, puis les poissons, puis elle */ if(s->abri>0)s->abri-=DT; joueuse(s,k); if(s->dead||s->won)return;
#ifdef CHASSE
  if(nriv&&!s->neuve){int*p=s->rh[s->rn%192];p[0]=s->x;p[1]=s->y;s->rn++;}
#endif
  s->hor+=s->taux;
  if(nrv){int k=s->rvk;s->rvk++; for(int i=0;i<nrv;i++){const Ent*e=&ent[irv[i]];float ax,ay,bx,by;int k1=s->rvk;s->rvk=k;revD(s,e,&ax,&ay);s->rvk=k1;revD(s,e,&bx,&by);int dx=bx-ax,dy=by-ay; if(!dx&&!dy)continue;
    int hh=hautde(s),L=s->x-4,T_=s->y-hh,R_=s->x+4,B_=s->y-basde(s); float df=(RVT[k1%268]-RVT[k%268])/DT; bool av=rec(L,T_,R_,B_,e->x+ax,e->y+ay,e->w,e->h);
    if((s->st==REVE&&av)||(s->st==CLIMB&&rec(L+s->face,T_,R_+s->face,B_,e->x+ax,e->y+ay,e->w,e->h))){s->x+=dx;s->y+=dy;metlift(s,dx?(e->nx[0]-e->x)*df:0,dy?(e->ny[0]-e->y)*df:0);}      // il l'emporte
    else if(s->st!=REVE&&rec(L,T_,R_,B_,e->x+bx,e->y+by,e->w,e->h)){tuer(s);return;}}}      // (il la pousserait : on evite)
  if(noi)oiseau(s); if(nme)meduses(s); if(nrz)secousses(s); if(aCass){cassettes(s);if(s->dead)return;} s->wasGround=s->ground;
  for(int i=0;i<nb;i++){int t=ent[ibl[i]].t; if(t==E_ZIP){zip(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_ETOILE)etoile(s,i);else if(t==E_KEVIN){kevin(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_BOITE){boite(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_GRILLE){grilleBouge(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_MOTEUR){moteur(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_CHUTE){chute(s,i);s->b[i].lx=s->b[i].ly=0;}else if(t==E_ECHANGE){s->b[i].lx=s->b[i].ly=0;echange(s,i);}else bloc(s,i);} for(int i=0;i<npl;i++)plateforme(s,i); if(nlu)lunes(s); s->evDash=false;
  s->retard+=1-s->taux; if(s->oE){oshiro(s);ralenti(s);} if(s->nE)neige(s); s->onde++; if(s->bul&&s->st!=DASH&&s->st!=BULLE&&s->st!=ROUGE){s->rt[s->bul-1]=1;s->bul=0;}
  lave(s);  for(int i=0;i<MR;i++){if(s->rt[i]>0)s->rt[i]-=DT;if(s->tcd[i]>0)s->tcd[i]-=DT;}}
int CDB=0;      // le rythme des blocs musicaux peut glisser d'une ou deux images : tire au hasard pendant les essais de tolerance
static int PAT=0; void pas(Etat*s,int k);
void naitre(Etat*s){memset(s,0,sizeof*s);if(nrv)s->rvk=(short)ent[irv[0]].a;s->taux=1;s->x=(int)rintf(SX);s->y=(int)rintf(SY);s->rx=SX-s->x;s->ry=SY-s->y; /* un reste d'apport : la position exacte compte */ s->face=1;s->dashes=maxdash;s->sta=110;s->maxFall=160;s->cold=COLD0;s->slideT=1.2f;s->ground=true;s->aimx=1;s->feu=60*DT;s->cas=-1;if(CN){float d=.0166667f*CTE;int U=CF0+3,b=(int)ceilf(U*d*6-.001f);s->bi=8-b;s->bt=b/6.f-U*d+1e-6f;s->ci=s->bi<0?(CA0+CN-1)%CN:CA0;s->cas=1<<s->ci;if(s->bi%8==7)s->cas|=(1<<(4+s->ci))|(1<<(4+(s->ci+1)%CN));for(int i=0;i<2+CDB+CATT;i++)musique(s,d);}s->fmul=COLD0?.5f:1;if(COLD0)s->feu=26.5f*DT;s->neuve=s->laveDort=true;s->vent=s->ventB=VX0;s->ventY=s->ventYB=VY0;s->cam=cible_cam(s);if(aNeige)s->camx=cible_camx(s);if(noi){const Ent*e=&ent[ioi[0]];s->oi.x=e->x;s->oi.y=e->y;if(s->x>e->x)s->oi.st=3;} for(int g=0;g<nlu;g++){Lune*L=&s->lu[g];for(int z=0;z<nent;z++){const Ent*e=&ent[z];if((e->t==E_LUNE&&(int)e->a==g)||(e->t==E_JT&&e->b==-1-g))if(s->x+4>e->x&&s->x-4<e->x+e->w&&fabsf(s->y-e->y)<.5f){L->yL=.95f;L->sT=.3f;}} L->ey=4*sinf(luPh[g])+12*(.5f-.5f*cosf(3.14159265f*L->yL));L->oy=(short)rintf(L->ey);} {int sy=0;for(int g=0;g<nlu;g++)if(s->lu[g].yL>0)sy=s->lu[g].oy;s->y+=sy;} for(int i=0;i<nme;i++){const Ent*e=&ent[ime[i]];s->me[i].x=e->x;s->me[i].y=e->y;s->me[i].bub=e->a>0;}for(int i=0;i<npo;i++){Pois*p=&s->po[i];const Ent*e=&ent[ipo[i]];p->ph=fmodf(e->c+239,240);      /* le jeu bouge les poissons avant elle : ils ont une image d'avance */ p->ax=e->x;p->ay=e->y;p->x=p->ax+3*sinf(p->ph*.05235988f);p->y=p->ay+2*sinf(p->ph*.02617994f);p->ly=e->y+2*sinf((e->c-62)*.02617994f);}if(ilave>=0)s->lave=ent[ilave].t==E_SANDWICH?RY+RH-14:ent[ilave].a>0?RY+RH+16:SY+32;
  for(int i=0;i<nb;i++){s->b[i].x=ent[ibl[i]].x;s->b[i].y=ent[ibl[i]].y;s->b[i].col=true;if(ent[ibl[i]].t==E_BOITE)s->b[i].tm=ent[ibl[i]].a;} for(int i=0;i<npl;i++){s->p[i].x=ent[ipl[i]].x;s->p[i].y=ent[ipl[i]].y;s->p[i].t=ent[ipl[i]].c;} for(int i=0;i<nme;i++){Med*m=&s->me[i];if(m->bub||m->mort)continue;int y=m->y,k=0;while(k<40&&!meSol(s,m->x,y)){y++;k++;}if(k<40)m->y=y;} /* une meduse sans bulle a eu le temps de se poser */ if(PAT){for(int i=0;i<PAT;i++)pas(s,0);s->im=0;s->won=false;}}      // PAT : elle patiente avant de partir (eclairs mobiles, poissons)
void charger(const char*f){CN=0;nMBUT=0;PAT=0;iboi=-1;nrz=0;nmo=0;nriv=0;nrv=0;for(int k=0;k<268;k++){double T=80./36,j=k<1?1:k<=134?k:k-134,p=(T-j*0.0166667)/T;if(p<0)p=0;if(k<=134)p=1-p;RVT[k]=k?.5-.5*cos(3.14159265358979*p):0;}ATTENDRE=0;INTERM=0;KEVMAX=0;SURKEV=0;FILE*F=fopen(f,"r");char m[32];nent=nb=nsol=njt=nv=npl=0;ilave=-1;neau=0;aNeige=false;npo=nme=noi=nec=nfi=nres=nlu=0;aCass=espace=false;nbou=0;CAMY=0;VX0=VY0=LX=LY=0;VR=0; if(!F){perror(f);exit(1);}
  while(fscanf(F,"%31s",m)==1){
    if(!strcmp(m,"tenir"))fscanf(F,"%d",&TENIR); else if(!strcmp(m,"interm"))fscanf(F,"%d",&INTERM); else if(!strcmp(m,"kevmax"))fscanf(F,"%d",&KEVMAX); else if(!strcmp(m,"surkev"))fscanf(F,"%d",&SURKEV); else if(!strcmp(m,"medbut")){fscanf(F,"%f%f%f%f",&MBUT[0],&MBUT[1],&MBUT[2],&MBUT[3]);nMBUT=1;} else if(!strcmp(m,"patience"))fscanf(F,"%d",&PAT); else if(!strcmp(m,"secousse")){if(nrz<8){fscanf(F,"%d%d%d%d",&rz[nrz][0],&rz[nrz][1],&rz[nrz][2],&rz[nrz][3]);nrz++;}} else if(!strcmp(m,"blocs"))fscanf(F,"%d%f%d%d%d",&CN,&CTE,&CA0,&CF0,&CATT); else if(!strcmp(m,"ailee"))ailee=true; else if(!strcmp(m,"envol"))envol=true; else if(!strcmp(m,"espace"))espace=true; else if(!strcmp(m,"rythme"))fscanf(F,"%d",&VR); else if(!strcmp(m,"attendre"))fscanf(F,"%d",&ATTENDRE);
    else if(!strcmp(m,"regard"))fscanf(F,"%f%f",&LX,&LY); else if(!strcmp(m,"vent")){float v;int a;fscanf(F,"%f%d",&v,&a);if(a)VY0=v;else VX0=v;} else if(!strcmp(m,"enroule"))fscanf(F,"%d",&CAMY); else if(!strcmp(m,"salle"))fscanf(F,"%d%d%d%d",&RX,&RY,&RW,&RH); else if(!strcmp(m,"cible"))fscanf(F,"%d%d%d%d",&TX,&TY,&TW,&TH);
    else if(!strcmp(m,"voisine")){fscanf(F,"%d%d%d%d",&vo[nv][0],&vo[nv][1],&vo[nv][2],&vo[nv][3]);if(nv<31)nv++;}
    else if(!strcmp(m,"depart"))fscanf(F,"%f%f",&SX,&SY); else if(!strcmp(m,"regles"))fscanf(F,"%d%d%d",&maxdash,&norefill,&COLD0);
    else if(!strcmp(m,"grille")){fscanf(F,"%d%d%d%d",&gx,&gy,&gw,&gh);char l[MAXG+2];for(int j=0;j<gh;j++){fscanf(F,"%1023s",l);for(int i=0;i<gw;i++)grille[j][i]=l[i]=='#';}}
    else if(!strcmp(m,"objet")){Ent*e=&ent[nent];memset(e,0,sizeof*e);fscanf(F,"%d%f%f%f%f%f%f%f%d",&e->t,&e->x,&e->y,&e->w,&e->h,&e->a,&e->b,&e->c,&e->n);if(e->t==E_NEIGE)aNeige=true;if(e->t==E_FILET&&nfi<64)ifi[nfi++]=nent; if(e->t>=E_SPRING_U&&e->t<=E_SPRING_R&&nres<32)ires[nres++]=nent; if(e->t==E_ECLAIR&&nec<128)iec[nec++]=nent; if(e->t==E_OISEAU&&noi<8)ioi[noi++]=nent; if(e->t==E_MEDUSE&&nme<MME)ime[nme++]=nent; if(e->t==E_POISSON&&npo<MPO){e->b=npo;ipo[npo++]=nent;}for(int i=0;i<e->n;i++)fscanf(F,"%f%f",&e->nx[i],&e->ny[i]);
      for(int i=1;i<e->n;i++)e->cum[i]=e->cum[i-1]+sqrtf((e->nx[i]-e->nx[i-1])*(e->nx[i]-e->nx[i-1])+(e->ny[i]-e->ny[i-1])*(e->ny[i]-e->ny[i-1]));
      if(e->t==E_EAU){if(neau<16){eaux[neau][0]=e->x;eaux[neau][1]=e->y;eaux[neau][2]=e->w;eaux[neau++][3]=e->h;}}
      if(e->t==E_CASS)aCass=true; if(e->t==E_RIVALE)nriv++; if(e->t==E_REVE&&e->n&&nrv<8)irv[nrv++]=nent; if(e->t==E_BOUTON){if(nbou<32)ibo[nbou]=nent;e->c=nbou++;} if(e->t==E_KILL&&e->b>0){if(nmo<8){imo[nmo++]=nent;e->b=nmo;}else e->b=0;} if((e->t==E_BOUNCE||e->t==E_ZIP||e->t==E_ECHANGE||e->t==E_ETOILE||e->t==E_CHUTE||e->t==E_MOTEUR||e->t==E_GRILLE||e->t==E_KEVIN||e->t==E_BOITE)&&nb<MB){if(e->t==E_BOITE)iboi=nb;ibl[nb++]=nent;} if(e->t==E_JT&&e->b>0&&npl<4){ipl[npl++]=nent;e->a=npl;} if(e->t==E_ICE||e->t==E_REVE||e->t==E_BARRIER||e->t==E_SOLID||e->t==E_DASHBLOC||e->t==E_CASS||e->t==E_LUNE)isol[nsol++]=nent; if(e->t==E_LUNE){int g=(int)e->a;if(g>=MLU){fprintf(stderr,"trop de blocs de lune\n");exit(1);}luPh[g]=e->c;if(g>=nlu)nlu=g+1;} if(e->t==E_LAVE||e->t==E_SANDWICH)ilave=nent; if(e->t==E_JT)ijt[njt++]=nent; nent++;}
  } fclose(F); ranger();}
int nb_blocs(void){return nb;}
bool aCassette(void){return aCass;}
int phaseCass(const Etat*s){return CN?s->ci*8+(s->bi&7):s->cas%160/16;}
bool rythme(void){return VR>0;}

void voirPois(const Etat*s,int i,float*o){const Pois*p=&s->po[i];const Ent*e=&ent[ipo[i]];o[0]=poX(p,e);o[1]=poY(p,e);o[2]=p->x;o[3]=p->y;o[4]=p->st;o[5]=p->ne;}
