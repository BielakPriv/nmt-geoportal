# NMT z Geoportalu (GUGiK WCS)

Wrzucenie obwiedni `obwiednie/NAZWA.geojson` (wielokąt w EPSG:2180) uruchamia zadanie GitHub Actions, które:
1. pobiera NMT 1 m (PL-EVRF2007-NH) z usługi WCS Geoportalu w kaflach 1 km,
2. skleja kafle i przycina do obwiedni,
3. zapisuje `nmt/NAZWA_NMT1m_EPSG2180.asc.gz` (Arc/Info ASCII Grid, gzip) i `nmt/NAZWA_raport.txt`.

Ręczne uruchomienie: zakładka Actions → "Pobierz NMT z Geoportalu" → Run workflow.
Dane NMT: © GUGiK, udostępniane bezpłatnie (pzgik).
