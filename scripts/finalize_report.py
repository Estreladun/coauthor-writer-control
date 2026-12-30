from pathlib import Path
import pandas as pd,json
R=Path(__file__).resolve().parents[1];T=R/'results/tables'
def markdown(df):
 cols=list(df);lines=['| '+' | '.join(cols)+' |','| '+' | '.join(['---']*len(cols))+' |'];lines.extend('| '+' | '.join(map(str,row))+' |' for row in df.itertuples(index=False,name=None));return '\n'.join(lines)
s=pd.read_csv(T/'stage_acceptance.csv');stage=pd.DataFrame({'Stage':s.stage,'Rounds':s['rounds'],'Acceptance':s.acceptance_rate.map(lambda x:f'{x:.2%}'),'95% CI':[f'[{lo:.2%}, {hi:.2%}]' for lo,hi in zip(s.ci_low,s.ci_high)]})
g=pd.read_csv(T/'gee_primary_coefficients.csv');g=g[g.feature.str.contains('hedge|connector')];gee=pd.DataFrame({'Feature':g.feature.str.replace('z_',''),'OR / 1 SD':g.odds_ratio.map(lambda x:f'{x:.3f}'),'95% CI':[f'[{lo:.3f}, {hi:.3f}]' for lo,hi in zip(g.ci_low,g.ci_high)],'Holm p':g.p_holm_language.map(lambda x:f'{x:.3f}')})
m=pd.read_csv(T/'model_performance.csv');model=m[['model','feature_group','macro_f1','balanced_accuracy','auroc']].copy()
for col in ['macro_f1','balanced_accuracy','auroc']:model[col]=model[col].map(lambda x:f'{x:.4f}')
i=pd.read_csv(T/'language_increment.csv');inc=pd.DataFrame({'Model':i.model,'Metric':i.metric,'C - B':i.difference.map(lambda x:f'{x:+.5f}'),'95% CI':[f'[{lo:+.5f}, {hi:+.5f}]' for lo,hi in zip(i.ci_low,i.ci_high)]})
text=(R/'sources/result_template.md').read_text()
for key,value in [('STAGE',stage),('GEE',gee),('MODEL',model),('INCREMENT',inc)]:text=text.replace('__'+key+'_TABLE__',markdown(value))
(R/'reports'/('\u5b9e\u9a8c\u7ed3\u679c\u8bf4\u660e.md')).write_text(text,encoding='utf-8')
print('RESULT_REPORT_COMPLETE')
