"""coeurs.py : les coeurs de la vraie partie, chapitre par chapitre (A B C)"""
import re,os; s=open(os.path.expanduser("~/Developer/celeste-bot/partie/Saves/0.celeste")).read(); t=0
for m in re.finditer(r'<AreaStats ID="(\d+)"(.*?)</AreaStats>',s,re.S):
    c=["x" if 'HeartGem="true"' in x else "." for x in re.findall(r'<AreaModeStats .*?>',m.group(2))]; t+=c.count("x"); print(m.group(1),"".join(c),end="  ")
print("| total",t)
