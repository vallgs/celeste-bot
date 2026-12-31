// rejouer <monde> <touches> : rejoue une suite de touches (une par image) et ecrit chaque image
#include "madeline.h"
int main(int c,char**v){charger(v[1]);Etat s;naitre(&s);FILE*F=fopen(v[2],"r");int k;const char*M[]={"StNormal","StClimb","StDash","StLaunch","StStarFly","StDreamDash","StBoost","StRedDash","StHitSquash","StSwim"};
  while(fscanf(F,"%d",&k)==1){pas(&s,k);printf("%.4f %.4f %.3f %.3f %s %d %d %d %d %d %.4f %.4f %d %.3f %.2f %.2f %d\n",s.x+s.rx,s.y+s.ry,s.vx,s.vy,M[s.st],s.dashes,s.ground,s.cold,s.dead,s.won,s.b[0].x+s.b[0].mx,s.b[0].y+s.b[0].my,s.b[0].st,s.feu*60,s.ox,s.oy,s.duck);if(s.dead||s.won)break;}return 0;}
