# Transport Data Dashboard

Streamlit dashboard pre vizualizaciu prepravnych objednavok z datasetu `Transport_Data_2025.xlsx`.

## Lokalne spustenie

```powershell
pip install -r requirements.txt
streamlit run app.py
```

## Verejny deployment cez Streamlit Community Cloud

1. Nahraj tento projekt do GitHub repozitara.
2. Na https://share.streamlit.io vytvor novu appku.
3. Ako repository vyber svoj GitHub repo.
4. Ako main file path nastav `app.py`.
5. Deployni aplikaciu.

Subory potrebne na deploy:

- `app.py`
- `streamlit_DV.py`
- `requirements.txt`
- `Transport_Data_2025.xlsx`
