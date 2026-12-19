# Research dossier: universities (M70)

**Status:** the sources behind `backend/data/universities.yaml` (M70, lane A, 2026-12-19). Tags as in the finance dossier: **S** fetched in this session, **R** recalled from the named source and to be checked by a later balance session, **D** derived, **A** an assumption with its basis. Wikipedia's API rate-limited this session (HTTP 429), so only two summaries were fetched; every other identity fact is R from the university's English Wikipedia article.

## 1. What the data holds

| Item | Value | Tag | Source |
| --- | --- | --- | --- |
| Count | 47 universities in the game's seven regions (about 40 asked for; the brief's named ones all present) | D | the brief, sub-task 1 |
| Identity | name, country, founding year | S or R per row | English Wikipedia, each university's article |
| Prestige 1-5 | 5: consistently in the global top 20 of the QS, THE and ARWU tables around 2010-2025; 4: top 100 or a national leader in engineering; 3: a regional leader | A, on R | QS World University Rankings, THE World University Rankings, ARWU (Shanghai), 2010-2025 editions |
| Technical strength 1-5 | from the subject tables for computer science and engineering (5: global top 20 in either) | A, on R | QS by subject (computer science and information systems; engineering and technology) |
| Business strength 1-5 | from the business and economics subject tables and the business school's MBA rank | A, on R | QS by subject (business and management studies; economics), FT Global MBA ranking |
| Leadership strength 1-5 | where alumni run large technology companies or governments; a game reading of the business and law tables | A | the founders and chief executives of the period (Stanford, Harvard, Penn, INSEAD, Oxford) |
| Class size | the students a careers partnership sees a year, 6-14: a partner's first look, not the real cohort (Stanford graduates about 1,700 undergraduates a year) | A | balance (formulas.md 69.5) |
| Year opened to partnerships | all from 2010 (the youngest, HKUST and NTU Singapore, opened in 1991) | D | founding years below |

## 2. The universities

Strengths are technical / business / leadership (the `skills.yaml` groups).

| Id | University | Country (region) | Founded | Identity tag | Prestige | Strengths | Class |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Stanford University | United States (north_america) | 1885 | S (founded 1885, Stanford, California) | 5 | 5 / 5 / 5 | 14 |
| 2 | Massachusetts Institute of Technology | United States (north_america) | 1861 | S (Cambridge, Massachusetts; founding year R) | 5 | 5 / 4 / 4 | 14 |
| 3 | Carnegie Mellon University | United States (north_america) | 1900 | R | 5 | 5 / 3 / 3 | 12 |
| 4 | University of California, Berkeley | United States (north_america) | 1868 | R | 5 | 5 / 4 / 3 | 14 |
| 5 | California Institute of Technology | United States (north_america) | 1891 | R | 5 | 5 / 2 / 2 | 6 |
| 6 | Harvard University | United States (north_america) | 1636 | R | 5 | 4 / 5 / 5 | 10 |
| 7 | Princeton University | United States (north_america) | 1746 | R | 4 | 4 / 3 / 4 | 8 |
| 8 | University of Washington | United States (north_america) | 1861 | R | 4 | 5 / 3 / 3 | 12 |
| 9 | Georgia Institute of Technology | United States (north_america) | 1885 | R | 4 | 5 / 3 / 3 | 12 |
| 10 | University of Illinois Urbana-Champaign | United States (north_america) | 1867 | R | 4 | 5 / 3 / 3 | 12 |
| 11 | The University of Texas at Austin | United States (north_america) | 1883 | R | 4 | 4 / 4 / 3 | 12 |
| 12 | Cornell University | United States (north_america) | 1865 | R | 4 | 4 / 4 / 3 | 10 |
| 13 | University of Michigan | United States (north_america) | 1817 | R | 4 | 4 / 4 / 4 | 12 |
| 14 | University of Pennsylvania | United States (north_america) | 1740 | R | 4 | 3 / 5 / 5 | 10 |
| 15 | Columbia University | United States (north_america) | 1754 | R | 4 | 4 / 5 / 4 | 10 |
| 16 | University of Waterloo | Canada (north_america) | 1957 | R | 4 | 5 / 3 / 2 | 14 |
| 17 | University of Toronto | Canada (north_america) | 1827 | R | 4 | 5 / 4 / 3 | 12 |
| 18 | McGill University | Canada (north_america) | 1821 | R | 3 | 4 / 3 / 3 | 10 |
| 19 | University of Cambridge | United Kingdom (europe) | 1209 | R | 5 | 5 / 4 / 4 | 10 |
| 20 | University of Oxford | United Kingdom (europe) | 1096 | R | 5 | 4 / 4 / 5 | 10 |
| 21 | Imperial College London | United Kingdom (europe) | 1907 | R | 5 | 5 / 3 / 3 | 10 |
| 22 | London School of Economics | United Kingdom (europe) | 1895 | R | 4 | 2 / 5 / 4 | 8 |
| 23 | ETH Zürich | Switzerland (europe) | 1855 | R | 5 | 5 / 3 / 3 | 10 |
| 24 | EPFL | Switzerland (europe) | 1853 | R | 4 | 5 / 2 / 3 | 8 |
| 25 | Technical University of Munich | Germany (europe) | 1868 | R | 4 | 5 / 3 / 3 | 12 |
| 26 | Delft University of Technology | Netherlands (europe) | 1842 | R | 4 | 5 / 2 / 3 | 10 |
| 27 | INSEAD | France (europe) | 1957 | R | 4 | 1 / 5 / 5 | 6 |
| 28 | Technion – Israel Institute of Technology | Israel (europe) | 1912 | R | 4 | 5 / 3 / 3 | 10 |
| 29 | Tsinghua University | China (east_asia) | 1911 | R | 5 | 5 / 4 / 4 | 14 |
| 30 | Peking University | China (east_asia) | 1898 | R | 5 | 4 / 4 / 4 | 12 |
| 31 | Zhejiang University | China (east_asia) | 1897 | R | 4 | 5 / 3 / 3 | 12 |
| 32 | Shanghai Jiao Tong University | China (east_asia) | 1896 | R | 4 | 5 / 3 / 3 | 12 |
| 33 | University of Tokyo | Japan (east_asia) | 1877 | R | 4 | 5 / 3 / 3 | 10 |
| 34 | KAIST | South Korea (east_asia) | 1971 | R | 4 | 5 / 2 / 3 | 10 |
| 35 | Seoul National University | South Korea (east_asia) | 1946 | R | 4 | 4 / 4 / 3 | 10 |
| 36 | Hong Kong University of Science and Technology | Hong Kong (east_asia) | 1991 | R | 4 | 4 / 4 / 3 | 8 |
| 37 | National Taiwan University | Taiwan (east_asia) | 1928 | R | 4 | 4 / 3 / 3 | 10 |
| 38 | National University of Singapore | Singapore (south_southeast_asia) | 1905 | R | 5 | 5 / 4 / 4 | 12 |
| 39 | Nanyang Technological University | Singapore (south_southeast_asia) | 1991 | R | 4 | 5 / 3 / 3 | 12 |
| 40 | Indian Institute of Technology Bombay | India (south_southeast_asia) | 1958 | R | 4 | 5 / 3 / 3 | 12 |
| 41 | Indian Institute of Technology Delhi | India (south_southeast_asia) | 1961 | R | 4 | 5 / 3 / 3 | 10 |
| 42 | Indian Institute of Science | India (south_southeast_asia) | 1909 | R | 4 | 5 / 2 / 2 | 6 |
| 43 | University of Melbourne | Australia (oceania) | 1853 | R | 4 | 4 / 4 / 3 | 10 |
| 44 | Australian National University | Australia (oceania) | 1946 | R | 4 | 4 / 3 / 4 | 8 |
| 45 | University of São Paulo | Brazil (latin_america) | 1934 | R | 3 | 4 / 3 / 3 | 12 |
| 46 | Monterrey Institute of Technology | Mexico (latin_america) | 1943 | R | 3 | 3 / 4 / 3 | 12 |
| 47 | University of Cape Town | South Africa (africa) | 1829 | R | 3 | 3 / 3 / 3 | 8 |

## 3. Notes on choices

| Item | Value | Tag | Source |
| --- | --- | --- | --- |
| Waterloo | prestige 4 but technical 5: its co-op programme is the largest in the world and feeds North American software firms | R | University of Waterloo article; co-op programme pages |
| INSEAD | a graduate business school: technical 1, business and leadership 5 | R | INSEAD article; FT Global MBA ranking (top 5 through the 2010s) |
| LSE | social science only: technical 2 | R | London School of Economics article |
| Caltech, IISc | small and research-led: class 6, business and leadership 2 | R | Caltech and Indian Institute of Science articles (Caltech enrols about 1,000 undergraduates) |
| Technion | placed in `europe` because the game's regions have no Middle East; Israel's firms sit in the European market elsewhere in the data | D | `regions.yaml` |
| Hong Kong, Taiwan | `east_asia` | D | `regions.yaml` |
| Chinese universities | Tsinghua and Peking at 5 from their 2015-2025 rise (both global top 20 by 2023); 2010 readings were lower, which the game does not model | A, on R | QS and THE 2010 and 2023 editions |
| Graduates' potential | prestige sets the mean (formulas.md 69.5: 115 + 14 × (prestige − 3)); the spread (22) keeps stars possible from a prestige-3 school | A | balance; Football Manager's youth intake as the model (brief) |
