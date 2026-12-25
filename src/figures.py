"""Render print-size Chinese figures from the study tables."""
from settings import SEED
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager, ticker
from matplotlib.lines import Line2D
import pandas as pd
import numpy as np
from scipy.stats import binomtest
from study import OUT, AGENTS, METRICS, load

INK, GRID = '#182F43','#DDE5EA'
COLORS = ['#006D77','#BA5124']
NAMES = ['成功','失败']
FOLDER = OUT/'figures'


def setup():
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    font = next((f for f in ['Microsoft YaHei','Noto Sans CJK SC','SimHei','PingFang SC'] if f in fonts),None)
    if not font:
        raise RuntimeError('Install a Chinese font, e.g. Noto Sans CJK SC')
    plt.rcParams.update({'font.family':font,'font.size':9,'axes.spines.top':False,
        'axes.spines.right':False,'axes.spines.left':False,'axes.edgecolor':GRID,
        'axes.unicode_minus':False,'xtick.color':INK,'ytick.color':INK,'text.color':INK,
        'axes.labelcolor':INK,'axes.titlecolor':INK,'pdf.fonttype':42,'axes.axisbelow':True})


def save(fig,name):
    FOLDER.mkdir(exist_ok=True,parents=True)
    for ext in ['png','pdf']:
        fig.savefig(FOLDER/f'{name}.{ext}',dpi=300,bbox_inches='tight',pad_inches=.12)
    plt.close(fig)


def legend(fig,names,markers):
    items=[Line2D([],[],ls='',marker=m,color=c,markersize=6,label=n)
           for n,m,c in zip(names,markers,COLORS)]
    fig.legend(handles=items,loc='upper right',ncol=2,frameon=False,
               bbox_to_anchor=(.995,1.01),handletextpad=.3,columnspacing=1)


def distribution(d,metrics,name,title):
    fig,axes=plt.subplots(len(metrics)//2,2,figsize=(7.4,2.75*(len(metrics)//2)+.7),squeeze=False)
    fig.subplots_adjust(top=1-.73/fig.get_figheight(),bottom=.42/fig.get_figheight(),wspace=.24,hspace=.43)
    fig.text(.06,.99,title,va='top',weight='bold',size=12)
    legend(fig,NAMES,['o','^'])
    rng=np.random.default_rng(SEED)
    for i,(ax,m) in enumerate(zip(axes.flat,metrics)):
        ax.set_title(f'（{chr(97+i)}）{METRICS[m]}',loc='left',weight='bold',fontsize=10,pad=8)
        ax.grid(axis='y',color=GRID,lw=.6)
        ax.tick_params(length=0,pad=4)
        for j,a in enumerate(AGENTS):
            for k,flag in enumerate([True,False]):
                v=d.loc[(d.agent==a)&(d.resolved==flag),m].to_numpy()
                x=j+[-.19,.19][k]
                col=COLORS[k]
                if m=='hunk_overlap':
                    avg=v.mean()
                    ci=binomtest(int(v.sum()),len(v)).proportion_ci(method='wilson')
                    ax.errorbar(x,avg,yerr=[[avg-ci.low],[ci.high-avg]],fmt=['o','^'][k],
                                color=col,ms=6,capsize=4,lw=1.5)
                    ax.text(x,ci.high+.04,f'{int(v.sum())}/{len(v)}',ha='center',color=col,size=8)
                else:
                    ax.boxplot(v,positions=[x],widths=.29,showfliers=False,patch_artist=True,
                               boxprops=dict(facecolor=col+'20',edgecolor=col),
                               medianprops=dict(color=col,lw=2),whiskerprops=dict(color=col),
                               capprops=dict(color=col))
                    ax.scatter(x+rng.uniform(-.112,.112,len(v)),v,s=10,marker=['o','^'][k],
                               color=col,alpha=.52,lw=0,zorder=3)
        ax.set_xticks([0,1],AGENTS.values())
        ax.set_xlim(-.53,1.53)
        if m!='n_steps':
            ax.yaxis.set_major_formatter(ticker.PercentFormatter(1,decimals=0))
            ax.set_ylim(-.025,1.13 if m=='hunk_overlap' else min(1.05,d[m].max()*1.1))
    save(fig,name)


def forest(t):
    fig,ax=plt.subplots(figsize=(7.7,4.75))
    fig.subplots_adjust(left=.17,right=.72,top=.85,bottom=.14)
    fig.text(.04,.97,'成功组与失败组的效应量',weight='bold',size=12,va='top')
    legend(fig,list(AGENTS.values()),['o','s'])
    ax.set_xlim(-.62,.76)
    ax.set_ylim(-.55,5.63)
    ax.set_yticks(range(6),list(METRICS.values())[::-1])
    ax.set_xlabel('Cliff’s δ    （正值表示成功组倾向于更高）')
    ax.axvline(0,color=INK,ls='--',lw=.85)
    ax.grid(axis='x',color=GRID,lw=.55)
    ax.tick_params(length=0,pad=5)
    for y in np.arange(.5,5,1):
        ax.plot([-.62,1.39],[y,y],lw=.7,color=GRID,clip_on=False)
    for x,label in [(1.02,'δ  [95% CI]'),(1.37,'校正 p')]:
        ax.text(x,5.65,label,ha='center',fontsize=8.5,weight='bold')
    for i,m in enumerate(METRICS):
        for j,a in enumerate(AGENTS):
            r=t[(t.metric==m)&(t.agent==a)].iloc[0]
            y=5-i+[.18,-.18][j]
            ax.errorbar(r.delta,y,xerr=[[r.delta-r.ci_low],[r.ci_high-r.delta]],
                        fmt=['o','s'][j],ms=5,color=COLORS[j],capsize=2.5,lw=1.3)
            ax.text(1.02,y,f'{r.delta:.2f}  [{r.ci_low:.2f}, {r.ci_high:.2f}]',
                    color=COLORS[j],va='center',ha='center',size=8)
            ax.text(1.37,y,f'{r.p_holm:.3f}',va='center',ha='center',size=8,
                    weight='bold' if r.p_holm<.05 else 'normal')
    save(fig,'03_effects')


def paired_figure():
    p=pd.read_csv(OUT/'paired.csv').set_index('metric').loc[list(METRICS)]
    fig,ax=plt.subplots(figsize=(7.4,3.5))
    fig.subplots_adjust(left=.18,right=.97,top=.76,bottom=.12)
    fig.text(.035,.97,'同一道题上，成功方的指标值与失败方相比',size=12,weight='bold',va='top')
    labels=['成功方更高','两者相同','失败方更高']
    left=np.zeros(len(p))
    for col,color,label in zip(['positive','ties','negative'],[COLORS[0],GRID,COLORS[1]],labels):
        ax.barh(range(len(p)),p[col],left=left,height=.68,color=color,label=label)
        for i,n in enumerate(p[col]):
            if n:
                ax.text(left[i]+n/2,i,str(n),ha='center',va='center',
                        color=INK if col=='ties' else 'white',weight='bold')
        left+=p[col].to_numpy()
    ax.set_yticks(range(len(p)),METRICS.values())
    ax.set_xlim(0,30)
    ax.set_xticks(range(0,31,5))
    ax.invert_yaxis()
    ax.set_xlabel('任务数（共 30 对）')
    ax.tick_params(length=0,pad=5)
    ax.legend(ncol=3,loc='lower left',bbox_to_anchor=(0,1),frameon=False,borderaxespad=0)
    save(fig,'04_paired')


def main():
    setup()
    d=load()
    distribution(d,list(METRICS)[:4],'01_behavior','执行过程中的四项行为指标')
    distribution(d,list(METRICS)[4:],'02_alignment','最终补丁与官方修复的对齐程度')
    forest(pd.read_csv(OUT/'tests.csv').query("scenario=='main'"))
    paired_figure()


if __name__=='__main__':
    main()
