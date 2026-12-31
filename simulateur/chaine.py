"""chaine.py : pour chaque salle du chapitre 8, les solutions trouvees et le mode (chaud / froid) a l'arrivee"""
import json,sys,glob,os,subprocess; R=os.path.expanduser("~/Developer/celeste-bot"); sys.path[:0]=[R+"/simulateur",R]; os.chdir(R)
from monde import *
Z=json.load(open("essais/salles_8A.json"))
O=["00","01","02","a-00","a-01","a-02","a-03","b-00","b-07b","b-07","c-00","c-01","c-02","c-03","c-04","d-00"]+[f"d-{i:02d}" for i in range(1,11)]+["d-10b","d-10c","d-11"]
def fin(k,p,f):
    m=json.load(open(f)); w,_=monde("9-Core",k,p["suite"],p["depart"],2,1,int("ch9sF" in f),"/tmp/z.txt",p.get("but")); open("/tmp/z_t.txt","w").write(" ".join(map(str,bits([(n,t) for n,t in m]+[(12,m[-1][1])])))); L=subprocess.run(["simulateur/rejouer",w,"/tmp/z_t.txt"],capture_output=True,text=True).stdout.splitlines()[-1].split(); return ("ok" if L[9]=="1" else "?")+(" ->froid" if L[7]=="1" else " ->chaud")
if __name__=="__main__":
    for k in O: print(k," | ".join(("FROID" if "ch9sF" in f else "chaud")+" "+fin(k,Z[k],f) for f in glob.glob(f"essais/ch9s_{k}_{Z[k]['suite']}_*.json")+glob.glob(f"essais/ch9sF_{k}_{Z[k]['suite']}_*.json")))
