# check_albacete.py
import json, sys
def normalize(s):
    import unicodedata, re
    if s is None: return ""
    t = str(s).strip()
    t = re.sub(r'^\s*\d{1,2}\s+','',t)
    t = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    return t
data = json.load(open('data.json', encoding='utf-8'))
# imprime primeras 30 claves normalizadas
print("Claves (primeras 40) en data.json (mostradas normalizadas):")
keys = list(data.keys())
for k in keys[:40]:
    print(" -", normalize(k))
print("\nBusca Albacete (diferentes normalizaciones):")
cands = [k for k in keys if 'albac' in normalize(k).lower()]
print("Claves que contienen 'albac':", cands)
# Si existe Albacete exacta:
for k in keys:
    if normalize(k).lower().startswith('albac'):
        print("\nEncontrado clave candidata:", k)
        try:
            print("Estructura años disponibles:", list(data[k].keys()) )
            # ejemplo: mostrar valor Extranjero, saldo_total, Ambos sexos, 2022, De 5 a 9 años
            y='2022'
            sexo='Ambos sexos'
            rango='De 5 a 9 años'
            v = data[k].get(y,{}).get(sexo,{}).get(rango,{}).get('Extranjero_saldo_total')
            print(f"Valor {k} - {y} - {sexo} - {rango} - Extranjero_saldo_total ->", v)
        except Exception as e:
            print("Error leyendo estructura:", e)
        break
else:
    print("No se ha encontrado una clave con 'albac' dentro de las claves. Copia aquí las claves que aparecen arriba y te ayudaré a mapearlas.")
