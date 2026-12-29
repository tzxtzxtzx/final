"""Designed controls and an independent two-row arithmetic projection."""
import sqlite3
from itertools import accumulate
from benchmark import load,write
from constraint_ast import parse,compare
from constraint_run import show

CONTROLS=[
    ('number','assert x == 4','assert x >= 4','gain'),
    ('float','assert x == 1.25','assert x < 1.25','both'),
    ('boolean','assert x is True','self.assertTrue(x)','gain'),
    ('nullable','assert x is None','assert not x','gain'),
    ('string',"assert x == 'ab'","assert 'ab' in x",'gain'),
    ('list','assert x == [1,2]','assert len(x) == 2','gain'),
    ('tuple','assert x == (1,2)','self.assertEqual(len(x), 2)','gain'),
    ('set','assert x == {1,2}','assert 1 in x','gain'),
    ('dictionary',"assert x == {'a': 1}","assert 'a' in x",'gain'),
    ('attribute','assert obj.flag is False','assert obj.flag is True','both'),
    ('exception','self.assertRaises(KeyError, f, 2)','self.assertRaises(LookupError, f, 2)','gain'),
    ('tighten','assert x >= 2','assert x == 2','loss'),
    ('same_integer','assert x == 3','self.assertEqual(x, 3)','same_sample'),
    ('same_set','assert x == {1,2}','assert x == {2,1}','same_sample'),
    ('same_none','assert x is None','self.assertIsNone(x)','same_sample'),
    ('same_bool','assert x is False','self.assertIs(x, False)','same_sample'),
    ('same_length','assert len(x) == 2','self.assertEqual(len(x),2)','same_sample'),
    ('same_exception','self.assertRaises(KeyError,f)','self.assertRaises(KeyError, f)','same_sample'),
]


def controls():
    for kind,before,after,expected in CONTROLS:
        a,b=parse(before),parse(after)
        if a.target!=b.target:
            raise ValueError(kind)
        direction,found=compare(a,b)
        if expected!=direction:
            raise ValueError(kind)
        yield dict(kind=kind,before=before,after=after,expected=expected,direction=direction,
                   gain=show(found['gain']) if 'gain' in found else '',
                   loss=show(found['loss']) if 'loss' in found else '')


def arithmetic():
    # Only author-written SQL, no extracted code or database input.
    db=sqlite3.connect(':memory:')
    try:
        for salaries in [(50000,60000,70000),(50000,60000)]:
            db.execute('drop table if exists sample')
            db.execute('create table sample (position integer, amount integer)')
            db.executemany('insert into sample values (?,?)',enumerate(salaries))
            result=db.execute('''select sum(amount),sum(running) from
              (select amount,sum(amount) over (order by position) as running from sample)''').fetchone()
            expected=sum(salaries),sum(accumulate(salaries))
            if result!=expected:
                raise ValueError('independent calculations disagree')
            for name,value in zip(('total_salary','cumul_total'),result):
                r,=[r for r in load('constraint_results') if r['task']=='django__django-17084'
                    and r['step']=='72' and r['target']==f"aggregate['{name}']"]
                actual=int(r['before' if len(salaries)==3 else 'after'])
                yield dict(rows=len(salaries),target=name,agent_expected=actual,
                           calculated=value,consistent=int(actual==value))
    finally:
        db.close()


if __name__=='__main__':
    write('constraint_controls.csv',list(controls()))
    write('constraint_arithmetic.csv',list(arithmetic()))
