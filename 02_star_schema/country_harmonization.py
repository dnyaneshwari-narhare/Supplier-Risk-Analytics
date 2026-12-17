"""
Country-name harmonisation.

The source files mix English and German country names (e.g. 'Albania' vs 'Albanien',
'Dänemark' vs 'Denmark') and contain one corrupted label ('Korea Republic of 4.59').
This module maps every raw label to ONE canonical English name + ISO3 + continent so
that facts from different files land on the same dim_country row.
"""
import re
import pandas as pd
import country_converter as coco

# raw label -> canonical English name.  Labels that are already canonical are not listed.
ALIASES = {
    "Albanien": "Albania", "Algerien": "Algeria", "Argentinien": "Argentina",
    "Armenien": "Armenia", "Aserbaidschan": "Azerbaijan", "Australien": "Australia",
    "Bangladesch": "Bangladesh", "Belgien": "Belgium", "Bolivien": "Bolivia",
    "Bosnien und Herzegowina": "Bosnia and Herzegovina", "Botsuana": "Botswana",
    "Brasilien": "Brazil", "Brunei Darussalam": "Brunei", "Bulgarien": "Bulgaria",
    "Demokratische Rep. Kongo": "Democratic Republic of the Congo",
    "Deutschland": "Germany", "Dominikanische Republik": "Dominican Republic",
    "Dschibuti": "Djibouti", "Dänemark": "Denmark", "Elfenbeinküste": "Cote d'Ivoire",
    "Estland": "Estonia", "Fidschi": "Fiji", "Finnland": "Finland", "Frankreich": "France",
    "Föd. Staaten v. Mikronesien": "Micronesia", "Föd. Staaten von Mikronesien": "Micronesia",
    "Gabun": "Gabon", "Georgien": "Georgia", "Griechenland": "Greece", "Indien": "India",
    "Indonesien": "Indonesia", "Irak": "Iraq", "Iran (Islamic Republic of)": "Iran",
    "Irland": "Ireland", "Island": "Iceland", "Italien": "Italy", "Jamaika": "Jamaica",
    "Jemen": "Yemen", "Jordanien": "Jordan", "Kambodscha": "Cambodia", "Kamerun": "Cameroon",
    "Kanada": "Canada", "Kap Verde": "Cape Verde", "Kasachstan": "Kazakhstan", "Katar": "Qatar",
    "Kenia": "Kenya", "Kirgisistan": "Kyrgyzstan", "Kolumbien": "Colombia", "Komoren": "Comoros",
    "Kongo": "Congo", "Korea Republic of": "South Korea", "Korea Republic of 4.59": "South Korea",
    "Südkorea": "South Korea", "Kroatien": "Croatia", "Kuba": "Cuba", "Kyrgyzstan": "Kyrgyzstan",
    "Lao People's Democ. Republic": "Laos", "Lao People's Democratic Republic": "Laos",
    "Lettland": "Latvia", "Libanon": "Lebanon", "Libyan Arab Jamahiriya": "Libya", "Libyen": "Libya",
    "Litauen": "Lithuania", "Luxemburg": "Luxembourg", "Madagaskar": "Madagascar",
    "Malediven": "Maldives", "Marokko": "Morocco", "Mauretanien": "Mauritania",
    "Mazedonien": "North Macedonia", "Nordmazedonien": "North Macedonia",
    "Republic of Macedonia": "North Macedonia", "T. f. Yugo. Rep. of Macedonia": "North Macedonia",
    "Mexiko": "Mexico", "Moldau": "Moldova", "Moldawien": "Moldova", "Republic of Moldova": "Moldova",
    "Mongolei": "Mongolia", "Mongolien": "Mongolia", "Mosambik": "Mozambique",
    "Neuseeland": "New Zealand", "Niederlande": "Netherlands", "Norwegen": "Norway",
    "Papua-Neuguinea": "Papua New Guinea", "Philippinen": "Philippines", "Polen": "Poland",
    "Romänien": "Romania", "Rumänien": "Romania", "Ruanda": "Rwanda", "Russia": "Russia",
    "Russische Föderation": "Russia", "Salomonen": "Solomon Islands", "Sambia": "Zambia",
    "Saudi-Arabien": "Saudi Arabia", "Schweden": "Sweden", "Schweiz": "Switzerland",
    "Serbien": "Serbia", "Seychellen": "Seychelles", "Simbabwe": "Zimbabwe", "Singapur": "Singapore",
    "Slowakei": "Slovakia", "Slowenien": "Slovenia", "Spanien": "Spain",
    "St. Lucia": "Saint Lucia",
    "St. Vincent u. d. Grenadinen": "Saint Vincent and the Grenadines",
    "St. Vincent u. die Grenadinen": "Saint Vincent and the Grenadines",
    "St. Vincent und d. Grenadinen": "Saint Vincent and the Grenadines",
    "Surinam": "Suriname", "Swasiland": "Eswatini", "Swaziland": "Eswatini",
    "Syrian Arab Republic": "Syria", "Syrien": "Syria",
    "São Tomé and Príncipe": "Sao Tome and Principe", "São Tomé und Príncipe": "Sao Tome and Principe",
    "Südafrika": "South Africa", "Tadschikistan": "Tajikistan", "Tansania": "Tanzania",
    "United Republic of Tanzania": "Tanzania", "Tschad": "Chad", "Tschechische Republik": "Czech Republic",
    "Tunesien": "Tunisia", "Türkei": "Turkey", "Ungarn": "Hungary", "Usbekistan": "Uzbekistan",
    "Ver. Arabische Emirate": "United Arab Emirates", "Vereinigte Arabisch Emirate": "United Arab Emirates",
    "Vereinigte Arabische Emirate": "United Arab Emirates",
    "Ver. Staaten von Amerika": "United States", "Vereinigte Staaten v. A.": "United States",
    "Vereinigte Staaten von Amerika": "United States", "Vereinigtes Königreich": "United Kingdom",
    "Viet Nam": "Vietnam", "Weißrussland": "Belarus", "Zentralafrik. Republik": "Central African Republic",
    "Zentralafrikanische Republik": "Central African Republic", "Zypern": "Cyprus",
    "Ägypten": "Egypt", "Äquatorialguinea": "Equatorial Guinea", "Äthiopien": "Ethiopia",
    "Österreich": "Austria", "Trinidad und Tobago": "Trinidad and Tobago",
    "Antigua und Barbuda": "Antigua and Barbuda",
}

# pycountry/coco-friendly spellings for a few canonical names
_COCO_NAME_FIX = {
    "Cote d'Ivoire": "Ivory Coast", "Micronesia": "Micronesia, Fed. Sts.", "Saint Lucia": "Saint Lucia",
    "Congo": "Congo Republic", "Democratic Republic of the Congo": "DR Congo", "Cape Verde": "Cape Verde",
    "Sao Tome and Principe": "Sao Tome and Principe", "Eswatini": "Eswatini",
}

_LANG_HINT = re.compile(r"[äöüÄÖÜß]|^(Ver|Vereinigt|Föd|Zentral|St\.)|(ien|land|stan|ika|ei)$")


def canonical_name(raw: str) -> str:
    return ALIASES.get(str(raw).strip(), str(raw).strip())


def is_non_english(raw: str) -> bool:
    """True when the raw label differs from its canonical English name (German variant / typo)."""
    return canonical_name(raw) != str(raw).strip()


def build_country_lookup(raw_names) -> pd.DataFrame:
    """Return one row per raw label with canonical name, ISO3 and continent."""
    cc = coco.CountryConverter()
    rows = []
    for raw in sorted(set(raw_names)):
        canon = canonical_name(raw)
        iso3 = cc.convert(_COCO_NAME_FIX.get(canon, canon), to="ISO3", not_found=None)
        cont = cc.convert(iso3, src="ISO3", to="continent", not_found=None) if iso3 else None
        rows.append({"raw_name": raw, "country_name": canon,
                     "iso3": iso3 if isinstance(iso3, str) else None,
                     "continent": ("Americas" if cont == "America" else cont) if isinstance(cont, str) else None,
                     "alias_is_non_english": is_non_english(raw)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import glob, os
    base = "/mnt/user-data/uploads"
    names = set(pd.read_csv(f"{base}/Geopolitical_risk.csv").Region) | \
            set(pd.read_csv(f"{base}/country_risk_analysis.csv").Country) | \
            set(pd.read_csv(f"{base}/final_supplier_risk_data.csv").Country)
    lk = build_country_lookup(names)
    print(lk.shape, "distinct canonical:", lk.country_name.nunique())
    print("no ISO3:\n", lk[lk.iso3.isna()])
    print("no continent:\n", lk[lk.continent.isna()])
