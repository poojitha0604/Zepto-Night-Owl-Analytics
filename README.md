# Zepto Night Owl Analytics

Are late-night grocery orders making or losing money? **Losing: -₹21.52 per night order, ₹6.32 lakh over 8 weeks.**

- **Live dashboard:** https://zepto-night-owl-analytics-dphqdkkmr8ggpngflbfsgi.streamlit.app
- **Report, with the CFO memo:** [report/Night_Owl_Report.pdf](report/Night_Owl_Report.pdf)
- **SQL for cleaning and the 12 questions:** [sql/night_owl.sql](sql/night_owl.sql)
- **Experiment statistics:** [analysis/experiment.py](analysis/experiment.py)
- **Dashboard code:** [app.py](app.py)

## Run it

Unzip the organiser's dataset into a folder named `raw/`, then:

```
duckdb < sql/night_owl.sql
pip install duckdb pandas numpy scipy
python analysis/experiment.py
```

The dashboard uses the cleaned data in `data/`:

```
pip install -r requirements.txt
streamlit run app.py
```
