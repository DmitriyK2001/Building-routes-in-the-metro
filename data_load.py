import pandas as pd
lines = pd.read_csv('lines.csv')
print(lines)
del lines['Unnamed: 0']
lines.loc[len(lines.index)] = ['Севастопольская', 9]
print(lines)
lines.to_csv('lines.csv')