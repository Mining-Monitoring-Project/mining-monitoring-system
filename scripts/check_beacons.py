import pandas as pd
b = pd.read_csv("data/processed/ssml_tarkwa_beacons.csv")
for c in ["SSML-T2 37/2024", "SSML-T2 18/2025", "SSML-T2 36/2024", "SSML-T2 20/2025"]:
    print("\n", c)
    print(b[b.code == c][["beacon", "lat_dms", "lon_dms"]].to_string(index=False))