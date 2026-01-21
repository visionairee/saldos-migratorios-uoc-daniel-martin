# process_data.py
"""
Versión mejorada: parsea la hoja y extrae provincias + "Total Nacional".
Genera data.json con valores numéricos listos para el frontend.
Uso:
  python process_data.py --input saldos_provincias.xlsx --output data.json
"""
import argparse
import json
import re
import unicodedata
import pandas as pd
from collections import defaultdict

def normalize(text):
    if text is None:
        return ""
    t = str(text).strip()
    # quitar código inicial "02 " si lo hay
    t = re.sub(r'^\s*\d{1,2}\s+', '', t)
    # normalizar acentos y espacios
    t = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
    t = re.sub(r'\s+', ' ', t).strip()
    return t

def try_number(cell):
    # si ya es número, devolverlo; si es string, intentar convertir respetando separado miles español
    if cell is None:
        return None
    if isinstance(cell, (int, float)):
        return float(cell)
    s = str(cell).strip()
    if s == '':
        return None
    # normalizar guiones raros
    s = s.replace('\u2212', '-').replace('−','-')
    # posibles formatos: "-1.234" (milificador con punto) o "-1,234" (decimal) -> asumimos formato español: '.' miles, ',' decimales
    # Primero eliminar espacios
    s = s.replace(' ', '')
    # Si contiene ',' y '.', decidir interpretación: si '.' antes of ',' assume '.' thousands and ',' decimal.
    if ',' in s and '.' in s:
        # "1.234,56" -> remove '.' and replace ',' -> decimal point
        s = s.replace('.', '').replace(',', '.')
    else:
        # If only '.' present and no ',', it might be thousands or decimal. We try to convert directly:
        # Try direct float first
        try:
            return float(s)
        except:
            # remove thousands dots
            s = s.replace('.', '')
    # replace comma as decimal separator
    s = s.replace(',', '.')
    try:
        return float(s)
    except:
        return None

def detect_columns(df_raw):
    # Busca columnas donde aparezcan las palabras 'España' y 'Extranjero' en las primeras filas
    cols = df_raw.shape[1]
    esp_idx = None
    ext_idx = None
    # mirar primeras 8 filas de cada columna
    for c in range(cols):
        text = ' '.join([str(x) for x in df_raw.iloc[0:8, c].fillna('')]).lower()
        if 'espa' in text and esp_idx is None:
            esp_idx = c
        if 'extranj' in text and ext_idx is None:
            ext_idx = c
    # heurística por defecto si no encuentra
    if esp_idx is None:
        esp_idx = 1
    if ext_idx is None:
        ext_idx = min(esp_idx + 9, cols-1)
    # asumimos tres subcolumnas consecutivas por bloque (total, exterior, interior)
    esp_sub = [esp_idx + i for i in range(3) if esp_idx + i < cols]
    ext_sub = [ext_idx + i for i in range(3) if ext_idx + i < cols]
    return {"esp_col": esp_idx, "ext_col": ext_idx, "esp_sub": esp_sub, "ext_sub": ext_sub}

def parse_sheet(df_raw):
    # df_raw: dataframe sin cabecera (header=None)
    df = df_raw.fillna('')
    nrows, ncols = df.shape
    colinfo = detect_columns(df_raw)
    data = {}
    current_province = None
    current_age = None
    current_sex = None

    # regex
    province_re = re.compile(r'^\s*\d{1,2}\s+(.+)$')  # "02 Albacete"
    year_re = re.compile(r'^\s*(2021|2022|2023)\s*$')
    # We'll also consider 'Total Nacional' as a special province name (aparece en el Excel)
    for i in range(nrows):
        row = df.iloc[i, :].tolist()
        first = str(row[0]).strip()

        # detect sex row
        row_join = ' '.join([str(x) for x in row]).lower()
        if 'ambos sexos' in row_join:
            current_sex = 'Ambos sexos'
            continue
        if 'hombres' in row_join and 'ambos' not in row_join:
            current_sex = 'Hombres'
            continue
        if 'mujeres' in row_join or 'mujer' in row_join:
            current_sex = 'Mujeres'
            continue

        # detect province lines: either "02 Albacete" or explicit "Total Nacional"
        mprov = province_re.match(first)
        if mprov:
            provname = mprov.group(1).strip()
            current_province = provname
            data.setdefault(current_province, {})
            current_age = None
            continue
        # If line contains 'Total Nacional', treat as province named 'Total Nacional'
        if first.lower().startswith('total nacional'):
            current_province = 'Total Nacional'
            data.setdefault(current_province, {})
            current_age = None
            continue

        # age section headings like 'De 0 a 4 años' or 'Total'
        if (first.lower().startswith('de ') and 'años' in first.lower()) or first.lower().startswith('total'):
            # unify label exact (keep same as in excel)
            current_age = first.strip() if first.strip() != '' else None
            # if 'Total' but there are other words, unify to 'Total'
            if current_age and current_age.lower().startswith('total'):
                current_age = 'Total'
            continue

        # year row:
        if year_re.match(first):
            year = year_re.match(first).group(1)
            # collect numeric values from esp_sub and ext_sub
            esp_vals = []
            ext_vals = []
            for c in colinfo['esp_sub']:
                esp_vals.append(try_number(row[c]))
            for c in colinfo['ext_sub']:
                ext_vals.append(try_number(row[c]))
            # normalize missing
            esp_vals = [v if v is not None else 0.0 for v in esp_vals]
            ext_vals = [v if v is not None else 0.0 for v in ext_vals]

            if not current_province:
                # no provincia actual: skip (defensive) -- but Total Nacional handled above
                continue

            prov = current_province
            data.setdefault(prov, {})
            data[prov].setdefault(year, {})
            sex = current_sex if current_sex else 'Ambos sexos'
            data[prov][year].setdefault(sex, {})
            age = current_age if current_age else 'Total'
            data[prov][year][sex].setdefault(age, {})

            keys = ['saldo_total', 'saldo_exterior', 'saldo_interior']
            # España
            for k_idx, key in enumerate(keys):
                val = esp_vals[k_idx] if k_idx < len(esp_vals) else 0.0
                data[prov][year][sex][age][f'España_{key}'] = val
            # Extranjero
            for k_idx, key in enumerate(keys):
                val = ext_vals[k_idx] if k_idx < len(ext_vals) else 0.0
                data[prov][year][sex][age][f'Extranjero_{key}'] = val
            # Totales combinados
            for key in keys:
                e = data[prov][year][sex][age].get(f'España_{key}', 0.0)
                x = data[prov][year][sex][age].get(f'Extranjero_{key}', 0.0)
                data[prov][year][sex][age][f'Total_{key}'] = e + x
            continue

    return data

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', '-i', default='saldos_provincias.xlsx')
    parser.add_argument('--output', '-o', default='data.json')
    args = parser.parse_args()

    df_raw = pd.read_excel(args.input, header=None, sheet_name=0, engine='openpyxl')
    parsed = parse_sheet(df_raw)

    # Normalize province names: quitar códigos iniciales de las claves si existieran
    normalized = {}
    for prov, data in parsed.items():
        name_clean = normalize(prov)
        normalized[name_clean] = data

    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(normalized, f, ensure_ascii=False, indent=2)

    print(f"Wrote {args.output} with {len(normalized)} provinces (claves normalizadas).")

if __name__ == '__main__':
    main()