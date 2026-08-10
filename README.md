# Cevovod za analizo glasovanj Državnega zbora RS

Preprost cevovod prenese poimenska glasovanja IX. mandata Državnega zbora iz
API-ja Parlameter, pripravi glasovalno matriko, izračuna podobnosti med poslanci
in izvozi omrežja za program Pajek.

## Zahteve

- Python 3.10 ali novejši
- internetna povezava samo za nov prenos podatkov
- Pajek za nadaljnjo analizo omrežij

Skripte uporabljajo samo Pythonovo standardno knjižnico.

## Uporaba

Skripte zaženi v naslednjem vrstnem redu:

```powershell
python download_data.py
python prepare_votes.py
python compute_similarities.py
python export_pajek.py
# ročni izračun Louvainovih particij v Pajku
python analyze_partitions.py
```

Ustvarjene datoteke se shranijo v mapo `data/`. Repozitorij že vsebuje
zamrznjeni surovi podatkovni posnetek, zato lahko korake od priprave glasovanj
naprej izvedete brez ponovnega prenosa.

## Podatki

Mapa `data/raw` vsebuje zamrznjeni posnetek prenosa, zaključenega 14. 7. 2026:

- `votes.csv`;
- `ballots.csv`;
- `people.csv`.

Posnetek omogoča ponovitev analize tudi, če se API ali podatki v njem pozneje
spremenijo. Če želite podatke prenesti na novo, zaženite `download_data.py`, ki
obstoječe datoteke v `data/raw` nadomesti z novim prenosom.

Prenos uporablja API `https://data.parlameter.si/v3` in naslednji obseg:

- mandat: `2` (IX. mandat);
- organizacija: `137` (Državni zbor);
- časovni interval: od 13. 5. 2022 do vključno 9. 4. 2026;
- samo poimenska glasovanja z glasovnicami;
- anonimna glasovanja niso vključena.

`download_data.py` ustvari:

- `data/raw/votes.csv`;
- `data/raw/ballots.csv`;
- `data/raw/people.csv`.

Pri osebah je navedena zadnja zabeležena poslanska skupina v mandatu, ne nujno
skupina ob času posameznega glasovanja. Osebe, ki so mandat končale brez
poslanske skupine, imajo oznako `NeP`; v referenčni particiji je vsaka od njih
samostojna, saj ne sestavljajo skupne formalne skupine.

## Priprava glasovanj

`prepare_votes.py` odstrani glasovanja o dnevnem redu, navzočnosti in
proceduralnih predlogih. Odstrani tudi glasovanja, pri katerih med možnostmi
`for`, `against` in `abstain` nista bili uporabljeni vsaj dve različni možnosti.
Rezultat je `data/processed/vote_matrix.csv`.

Prazen vnos v matriki pomeni, da za poslanca pri glasovanju ni uporabne
glasovnice. Ne pomeni samodejno odsotnosti.

## Modeli glasovanja

`compute_similarities.py` uporabi šest modelov:

| Model | Obravnava možnosti |
|---|---|
| M1 | za in proti; vzdržanost se izpusti |
| M2 | za, proti in vzdržanost so ločene kategorije |
| M3 | kot M2, z dodatno kategorijo odsotnosti |
| M4 | vzdržanost se združi z glasom proti |
| M5 | vzdržanost se združi z glasom za |
| M6 | ordinalni zapis: proti = −1, vzdržan = 0, za = 1 |

Za M1–M5 se izračunata SMC in povprečna kategorična Jaccardova podobnost. Za
M6 se izračunata Pearsonov koeficient in ordinalno ujemanje. Vsaka mera je
izračunana brez uteževanja in z uteževanjem glasovanj z normalizirano entropijo.
Par poslancev se upošteva, če imata najmanj 100 skupnih uporabnih glasovanj.

Rezultata sta:

- `data/processed/similarities.csv`;
- `data/processed/vote_entropy.csv`.

## Izvoz za Pajek

`export_pajek.py` za vsako kombinacijo modela, mere in uteževanja ustvari
neusmerjeno unijsko omrežje k najbližjih sosedov. Privzete vrednosti so
`k = 5`, `k = 10` in `k = 20`.

Omrežja se shranijo v `data/pajek/k5`, `data/pajek/k10` in
`data/pajek/k20`. Datoteka `data/pajek/groups.clu` vsebuje razvrstitev po
zadnji zabeleženi poslanski skupini. Številke skupin sledijo abecednemu vrstnem
redu kratic v `people.csv`; vsaka oseba z oznako `NeP` dobi svojo enoelementno
skupino.

Pri Pearsonovi podobnosti se pred gradnjo omrežja odstranijo nepozitivne
korelacije, ker izvožena omrežja niso predznačena.

## Louvainove particije

Vsako izbrano omrežje `.net` odpri v Pajku in nad njim izvedi Louvainovo
metodo. Pri analizi, za katero je bil pripravljen ta cevovod, so bile uporabljene
naslednje nastavitve:

- resolution: `1.0`;
- number of restarts: `20`;
- maximum iterations per restart: `20`;
- maximum levels per iteration: `20`;
- maximum repetitions per level: `50`.

Particijo shrani v isto mapo kot omrežje in imenu omrežja dodaj
`_louvain.clu`. Za omrežje `M2_jaccard_entropy_k10.net` je to na primer:

```text
data/pajek/k10/M2_jaccard_entropy_k10_louvain.clu
```

`analyze_partitions.py` samodejno najde vse tako poimenovane particije in
ustvari:

- `data/processed/partition_results.csv` z modularnostjo ter ujemanjem s
  poslanskimi skupinami po ARI in NMI;
- `data/processed/partition_comparisons.csv` z medsebojnimi primerjavami
  particij pri istem `k` in primerjavami iste različice med različnimi
  vrednostmi `k`.

Pri vrednotenju se uporabljajo samo vozlišča z vsaj eno povezavo. Skripta
obdela toliko particij, kolikor jih je uporabnik shranil; ni treba analizirati
vseh izvoženih omrežij.

Vrednosti `MANDATE_ID`, `HOUSE_ID`, časovni meji, `MIN_COMMON_VOTES` in
`K_VALUES` so zapisane na začetku ustreznih skript in jih je mogoče neposredno
spremeniti.
