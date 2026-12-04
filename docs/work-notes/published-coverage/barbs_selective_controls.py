"""Verify which comparison seats in the selective card are exactly the production comparison seats."""
from pathlib import Path
from barbs_inputs import packed
from barbs_source_layer import signature
from barbs_fixed_service import FIXROOT
from barbs_named_jobs import jdump
from library import TMP,write

def run():
    good={};rows=[]
    for lv in range(1,21):
        standard=packed(TMP/'parity/production'/f'level-{lv}.json.gz');select=packed(TMP/'parity/selective'/f'level-{lv}.json.gz')
        assert standard['gearWeights']==select['gearWeights']
        shared=set(standard['families'])&set(select['families']);same=[]
        for k in sorted(shared):
            equal=signature(standard,k)==signature(select,k);rows.append((lv,k,equal))
            if not equal:raise ValueError(('额外构筑的对照职业卡并不相同，需独立重投',lv,k))
            same.append(k)
        good[lv]=same
    write('barbs-selective-controls.csv',['等级','与普通生产输入共用的身份','完整卡及其配置权重是否相同'],rows)
    jdump(FIXROOT/'selective-control-proof.json',good)
if __name__=='__main__':run()
