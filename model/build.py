#!/usr/bin/env python3
"""Sumer plan: the five-year money model for both routes.

Run from the site folder:   python3 model/build.py

It recomputes the model and rewrites the marked parts of index.html,
route-a.html and route-b.html:

  <!--model:NAME--> ... <!--/model:NAME-->   tables, charts and calculators
  <span data-m="KEY">...</span>              single figures in running text

Change the assumptions in ROUTES, run it again, and every table, chart and
figure on the three pages follows. Money is in thousands of US dollars unless
a name ends in _iqd.
"""
import copy
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ar import AR  # noqa: E402

FX = 1520.0          # dinars per dollar: official rate for the public since 7 Oct 2026
YEARS = [2027, 2028, 2029, 2030, 2031]
TAX = 0.15           # corporate income tax
LICENCE_IQD = 10e9   # minimum capital for an own payment licence
MINUS = '−'
DASH = '–'
LANG = 'en'          # set by build() while it writes each language's pages
MISSING = set()


def t(text):
    """The text in the language being built. Arabic comes from model/ar.py."""
    if LANG == 'en' or re.search('[\u0600-\u06ff]', text):   # already Arabic
        return text
    if text not in AR:
        MISSING.add(text)
        return text
    return AR[text]

ROUTES = {
    'b': dict(
        orders=[45, 330, 1100, 2100, 3200],           # delivered orders a year, thousands
        aov_iqd=[30000, 31000, 32000, 33000, 34000],   # average order
        comm=0.08,                                     # commission on sales
        ads=[0, 0.005, 0.010, 0.015, 0.015],           # ads and store tools, share of sales
        deliv_iqd=[0, 300, 300, 300, 300],             # delivery margin per order
        wal=[0, 0, 10, 100, 220],                      # active wallets, year average, thousands
        wvol=[0, 0, 60, 60, 70],                       # paid per active wallet a month, dollars
        fee=0.008,                                     # fee on wallet payments
        share=[0.6, 0.6, 0.6, 0.6, 0.6],               # Sumer's share of that fee
        partners=[0, 0, 0, 150, 400],                  # fuel, rides, insurance revenue shares
        ops=0.025,                                     # payments, returns and fraud, share of sales
        pm=[81, 216, 384, 660, 900],                   # person-months
        pc=[1400, 1500, 1600, 1700, 1800],             # dollars a person-month, social security included
        mkt=[60, 380, 1000, 1600, 2100],
        tech=[25, 60, 150, 300, 400],
        legal=[35, 50, 120, 200, 250],
        office=[20, 60, 120, 200, 260],
        extra=[0, 0, 150, 300, 200],
        rew=0.25,                                      # building stage: share of commission and fees returned
        buyer_orders=3,                                # orders a first-year buyer places
        mkt_split=[('Merchant sign-up team and seller training', 0.30),
                   ('Paid social: TikTok, Instagram, Facebook', 0.25),
                   ('Creators and seller-made video', 0.20),
                   ('Referral points for buyers and sellers', 0.15),
                   ('Local press, events and street posters', 0.10)],
    ),
    'a': dict(
        orders=[0, 0, 250, 900, 1800],
        aov_iqd=[30000, 31000, 32000, 33000, 34000],
        comm=0.08,
        ads=[0, 0, 0, 0.010, 0.015],
        deliv_iqd=[0, 0, 0, 300, 300],
        wal=[1, 45, 200, 430, 650],
        wvol=[50, 80, 100, 120, 140],
        fee=0.008,
        share=[0.6, 0.6, 0.6, 0.7, 0.8],               # agent until mid 2030, own licence after
        partners=[0, 0, 0, 0, 300],
        ops=0.025,
        pm=[126, 264, 540, 840, 1080],
        pc=[1600, 1700, 1750, 1800, 1850],
        mkt=[40, 800, 1400, 1500, 1800],
        tech=[200, 250, 350, 500, 600],
        legal=[150, 150, 200, 400, 350],
        office=[40, 90, 150, 220, 280],
        extra=[30, 200, 400, 600, 800],
        rew=0.25,
        gate2=100,                                     # active wallets at the end of 2028, thousands
        active_share=0.30,                             # registered wallets active in a month
        mkt_split=[('First-payment and referral coins', 0.35),
                   ('Shop and agent sign-up in the field', 0.30),
                   ('Paid social: TikTok, Instagram, Facebook', 0.15),
                   ('Creators', 0.10),
                   ('Press, events and street posters', 0.10)],
    ),
}

LABELS = {
    'b': dict(extra='Wallet rollout', mkt='Marketing', tech='Technology',
              legal='Legal, licences and audit', rew='Points returned to users',
              ops='Payments, returns and fraud'),
    'a': dict(extra='Agent network', mkt='Marketing and user incentives',
              tech='Wallet platform and technology',
              legal='Compliance, licences and audit', rew='Coin-back to users',
              ops='Marketplace payments and returns'),
}


def run(p):
    """One route, five years. Returns a list of yearly dicts."""
    rows, cum, profitable_before = [], 0.0, False
    for i, year in enumerate(YEARS):
        gmv = p['orders'][i] * p['aov_iqd'][i] / FX
        comm = gmv * p['comm']
        ads = gmv * p['ads'][i]
        deliv = p['orders'][i] * p['deliv_iqd'][i] / FX
        volume = p['wal'][i] * p['wvol'][i] * 12
        gross_fee = volume * p['fee']
        wfee = gross_fee * p['share'][i]
        rev = comm + ads + deliv + wfee + p['partners'][i]
        ops = gmv * p['ops']
        people = p['pm'][i] * p['pc'][i] / 1000
        cost = (ops + people + p['mkt'][i] + p['tech'][i] + p['legal'][i]
                + p['office'][i] + p['extra'][i])
        pbr = rev - cost
        building = p['rew'] * (comm + gross_fee)
        if profitable_before:            # the 50% stage starts the year after the first profit
            rew, stage = max(building, 0.5 * pbr), 'B'
        else:
            rew, stage = building, 'A'
        pre = pbr - rew
        tax = TAX * pre if pre > 0 else 0.0
        net = pre - tax
        if pre > 0:
            profitable_before = True
        cum += net
        rows.append(dict(year=year, orders=p['orders'][i], gmv=gmv, comm=comm, ads=ads,
                         deliv=deliv, wal=p['wal'][i], volume=volume, wfee=wfee,
                         partners=p['partners'][i], rev=rev, ops=ops, people=people,
                         heads=p['pm'][i] / 12, mkt=p['mkt'][i], tech=p['tech'][i],
                         legal=p['legal'][i], office=p['office'][i], extra=p['extra'][i],
                         cost=cost, pbr=pbr, rew=rew, stage=stage, pre=pre, tax=tax,
                         net=net, cum=cum))
    return rows


def summary(rows):
    low = min(rows, key=lambda r: r['cum'])
    first = next((r['year'] for r in rows if r['pre'] > 0), None)
    return dict(low=low['cum'], low_year=low['year'], first=first,
                rew5=sum(r['rew'] for r in rows),
                spend5=sum(r['cost'] + r['rew'] for r in rows),
                rev5=sum(r['rev'] for r in rows))


def vary(p, **changes):
    q = copy.deepcopy(p)
    for key, change in changes.items():
        q[key] = change(q[key]) if callable(change) else change
    return q


def times(f):
    return lambda values: [v * f for v in values]


# ---------- formatting ----------

def money(v):
    """$ thousands in, short label out: $71K, $1.6M, a minus sign for losses."""
    sign = MINUS if v <= -0.5 else ''
    a = abs(v)
    if LANG == 'ar':
        return ltr(sign, short(a)) + ' دولار'
    if a >= 999.5:
        text = ('%.1f' % (a / 1000)).rstrip('0').rstrip('.') + 'M'
    else:
        text = '%.0fK' % a
    return '%s$%s' % (sign, text)


def short(a):
    """Arabic size without the currency: 2.3 مليون, 660 ألف."""
    if a >= 999.5:
        return ('%.1f' % (a / 1000)).rstrip('0').rstrip('.') + ' مليون'
    return '%.0f ألف' % a


def axis(v):
    """A chart label: the same as money() in English, no currency word in Arabic."""
    if LANG == 'en':
        return money(v) if abs(v) >= 0.5 else '$0'
    if abs(v) < 0.5:
        return '0'
    return ltr(MINUS if v < 0 else '', short(abs(v)))


def ltr(sign, text):
    """Keep a minus sign on the left of its number inside Arabic text."""
    if not sign:
        return text
    number, _, word = text.partition(' ')
    return '\u2066%s%s\u2069 %s' % (sign, number, word)


def cents(dollars):
    return ('%.2f دولار' % dollars) if LANG == 'ar' else '$%.2f' % dollars


def cell(v, blank_zero=False):
    if blank_zero and abs(v) < 0.5:
        return '<td>%s</td>' % DASH
    sign = MINUS if v <= -0.5 else ''
    return '<td>%s%s</td>' % (sign, format(abs(round(v)), ','))


def nice_step(span, max_intervals=5):
    exp = 10 ** math.floor(math.log10(span))
    for base in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10):
        step = base * exp
        if math.ceil(span / step - 1e-9) <= max_intervals:
            return step
    return 10 * exp


def pct(x):
    return ('%.2f' % x).rstrip('0').rstrip('.') + '%'


def iqd(v):
    return format(int(round(v)), ',')


def thousands(v):
    """A count held in thousands, written out: 45 -> 45,000."""
    return format(int(round(v * 1000)), ',')


# ---------- fragments ----------

def cols_chart(rows, first):
    top_value = max(max(r['rev'], r['cost'] + r['rew']) for r in rows)
    step = nice_step(top_value)
    top = step * math.ceil(top_value / step - 1e-9)
    out = ['<figure class="chart">',
           '<figcaption class="chart-title">%s</figcaption>' % t('Revenue and costs by year'),
           '<ul class="legend"><li><span class="sw sw-plan"></span>%s</li>'
           '<li><span class="sw sw-ink"></span>%s</li></ul>' % (t('Revenue'), t('Costs, rewards included')),
           ('<div class="cols" role="img" aria-label="%s">'
            % t('Revenue grows from %s in 2027 to %s in 2031. Costs, rewards included, grow from %s to %s. %s'))
           % (money(rows[0]['rev']), money(rows[-1]['rev']),
              money(rows[0]['cost'] + rows[0]['rew']), money(rows[-1]['cost'] + rows[-1]['rew']),
              t('The first profitable year is %d.') % first if first else t('No year to 2031 is profitable.')),
           '<div class="cols-plot">']
    k = 0
    while k * step <= top + 1e-6:
        out.append('<span class="gl" style="bottom:%s"><i>%s</i></span>'
                   % (pct(100 * k * step / top), axis(k * step)))
        k += 1
    out.append('<div class="cols-groups">')
    for n, r in enumerate(rows):
        total = r['cost'] + r['rew']
        out.append('<div class="cols-group" style="--i:%d">'
                   '<span class="col col-plan" style="--h:%s" tabindex="0" data-tip="%s"></span>'
                   '<span class="col col-ink" style="--h:%s" tabindex="0" data-tip="%s"></span>'
                   '</div>' % (n, pct(100 * r['rev'] / top), t('%d revenue %s') % (r['year'], money(r['rev'])),
                               pct(100 * total / top), t('%d costs %s') % (r['year'], money(total))))
    out.append('</div></div>')
    out.append('<div class="cols-x">')
    for r in rows:
        out.append('<div><b>%d</b><span>%s</span></div>' % (r['year'], axis(r['net'])))
    out.append('</div></div>')
    out.append('<p class="chart-note">%s</p>' % t('Under each year: profit or loss after rewards and tax.'))
    out.append('</figure>')
    return '\n'.join(out)


def line_chart(series, title, note):
    """series: list of (name, css suffix, [cash at each year end])."""
    low = min(min(v) for _, _, v in series)
    high = max(0.0, max(max(v) for _, _, v in series))
    step = nice_step(high - low)
    lo = step * math.floor(low / step + 1e-9)
    hi = step * math.ceil(high / step - 1e-9)
    span = hi - lo

    def ypos(v):
        return 100 * (hi - v) / span

    described = t('; ').join(t('%s falls to %s at the end of %d and stands at %s at the end of 2031')
                          % (name, money(min(v)), YEARS[v.index(min(v))], money(v[-1]))
                          for name, _, v in series)
    out = ['<figure class="chart">',
           '<figcaption class="chart-title">%s</figcaption>' % title]
    if len(series) > 1:
        out.append('<ul class="legend">%s</ul>' % ''.join(
            '<li><span class="sw sw-%s"></span>%s</li>' % (cls, name) for name, cls, _ in series))
    out.append('<div class="line" role="img" aria-label="%s">'
               % (t('Cash counted from zero at the start of 2027. %s.') % described))
    out.append('<div class="line-plot">')
    tick = lo
    while tick <= hi + 1e-6:
        zero = abs(tick) < 1e-6
        out.append('<span class="gl%s" style="top:%s"><i>%s</i></span>'
                   % (' gl-zero' if zero else '', pct(ypos(tick)), axis(0 if zero else tick)))
        tick += step
    out.append('<svg class="line-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">')
    for name, cls, values in series:
        pts = [(0, ypos(0))] + [(20 * (i + 1), ypos(v)) for i, v in enumerate(values)]
        path = 'M' + ' L'.join('%.2f,%.2f' % pt for pt in pts)
        if len(series) == 1:
            out.append('<path class="line-area area-%s" d="%s L100,%.2f L0,%.2f Z"/>'
                       % (cls, path, ypos(0), ypos(0)))
        out.append('<path class="line-path line-%s" d="%s"/>' % (cls, path))
    out.append('</svg>')
    for name, cls, values in series:
        lowest = min(values)
        for i, v in enumerate(values):
            x = 20 * (i + 1)
            out.append('<span class="dot dot-%s%s%s" style="left:%d%%;top:%s;--i:%d" tabindex="0" '
                       'data-tip="%s"></span>'
                       % (cls, ' dot-low' if v == lowest else '', ' tip-r' if x >= 60 else '',
                          x, pct(ypos(v)), i, t('%s, end of %d: %s') % (name, YEARS[i], money(v))))
        label = axis(values[-1]) if len(series) == 1 else '%s %s' % (name.split()[-1], axis(values[-1]))
        out.append('<span class="line-end" style="top:%s">%s</span>' % (pct(ypos(values[-1])), label))
    out.append('<span class="line-tick" style="left:0">%s</span>' % t('Start'))
    for i, year in enumerate(YEARS):
        out.append('<span class="line-tick" style="left:%d%%">%d</span>' % (20 * (i + 1), year))
    out.append('</div></div>')
    out.append('<p class="chart-note">%s</p>' % note)
    out.append('</figure>')
    return '\n'.join(out)


def pl_table(route, rows):
    lab = LABELS[route]

    def line(name, key, cls='', blank=False):
        return '<tr%s><th scope="row">%s</th>%s</tr>' % (
            ' class="%s"' % cls if cls else '', t(name),
            ''.join(cell(r[key], blank) for r in rows))

    def section(name):
        return '<tr class="ledger-sec"><th scope="row" colspan="6">%s</th></tr>' % t(name)

    for r in rows:
        r['other'] = r['ads'] + r['deliv'] + r['partners']
        r['adsdel'] = r['ads'] + r['deliv']
        r['walpart'] = r['wfee'] + r['partners']
    out = ['<table class="ledger ledger-wide">',
           '<thead><tr><th scope="col">%s</th>%s</tr></thead><tbody>'
           % (t('$ thousands'), ''.join('<th scope="col">%d</th>' % y for y in YEARS))]
    out.append(section('Activity'))
    if route == 'a':
        out.append(line('Active wallets, year average (thousands)', 'wal'))
        out.append(line('Paid through the wallet', 'volume'))
        out.append(line('Marketplace orders (thousands)', 'orders', blank=True))
    else:
        out.append(line('Delivered orders (thousands)', 'orders'))
        out.append(line('Sales through Sumer', 'gmv'))
        out.append(line('Active wallets, year average (thousands)', 'wal', blank=True))
    out.append(line('People, year average', 'heads'))
    out.append(section('Revenue'))
    if route == 'a':
        out.append(line("Sumer's share of wallet fees", 'wfee'))
        out.append(line('Marketplace commission', 'comm', blank=True))
        out.append(line('Ads, delivery and partner services', 'other', blank=True))
    else:
        out.append(line('Commission on orders', 'comm'))
        out.append(line('Ads, store tools and delivery margin', 'adsdel', blank=True))
        out.append(line('Wallet fees and partner services', 'walpart', blank=True))
    out.append(line('Total revenue', 'rev', 'ledger-total'))
    out.append(section('Costs'))
    out.append(line('People', 'people'))
    out.append(line(lab['mkt'], 'mkt'))
    if route == 'a':
        out.append(line(lab['extra'], 'extra'))
    out.append(line(lab['tech'], 'tech'))
    out.append(line(lab['legal'], 'legal'))
    out.append(line(lab['ops'], 'ops', blank=True))
    out.append(line('Office and admin', 'office'))
    if route == 'b':
        out.append(line(lab['extra'], 'extra', blank=True))
    out.append(line('Total costs before rewards', 'cost', 'ledger-total'))
    out.append(section('Result'))
    out.append(line('Profit before rewards', 'pbr'))
    out.append(line(lab['rew'], 'rew'))
    out.append(line('Tax at 15%', 'tax', blank=True))
    out.append(line('Profit or loss', 'net', 'ledger-total'))
    out.append(line('Cash, counted from zero', 'cum', 'ledger-total'))
    out.append('</tbody></table>')
    return '\n'.join(out)


def bars(items):
    """items: (name, $K). Drawn largest first on one baseline."""
    items = sorted(items, key=lambda it: -it[1])
    top = items[0][1]
    out = ['<ul class="bars">']
    for n, (name, value) in enumerate(items):
        out.append('<li class="bars-row" style="--i:%d"><span class="bars-name">%s</span>'
                   '<span class="bars-track"><span class="bars-fill" style="--w:%s"></span></span>'
                   '<span class="bars-val">%s</span></li>' % (n, t(name), pct(100 * value / top), money(value)))
    out.append('</ul>')
    return '\n'.join(out)


def cost_bars(route, rows):
    lab = LABELS[route]
    keys = [('People', 'people'), (lab['mkt'], 'mkt'), (lab['rew'], 'rew'), (lab['ops'], 'ops'),
            (lab['tech'], 'tech'), (lab['legal'], 'legal'), ('Office and admin', 'office'),
            (lab['extra'], 'extra')]
    return bars([(name, sum(r[key] for r in rows)) for name, key in keys])


def sens_table(cases):
    out = ['<table class="ledger">',
           '<thead><tr>%s</tr></thead><tbody>' % ''.join(
               '<th scope="col">%s</th>' % t(h) for h in
               ('Case', 'First profitable year', 'Lowest cash point', 'Result in 2031'))]
    for name, p in cases:
        rows = run(p)
        s = summary(rows)
        out.append('<tr><th scope="row">%s</th><td>%s</td><td>%s</td><td>%s</td></tr>'
                   % (t(name), s['first'] if s['first'] else t('After 2031'),
                      t('%s, end of %d') % (money(s['low']), s['low_year']), money(rows[-1]['net'])))
    out.append('</tbody></table>')
    return '\n'.join(out)


def assume_table(rows):
    out = ['<table class="ledger">',
           '<thead><tr>%s</tr></thead><tbody>' % ''.join(
               '<th scope="col">%s</th>' % t(h) for h in ('Input', 'Value in the model', 'Where it comes from'))]
    for name, value, basis, tag in rows:
        out.append('<tr><th scope="row">%s</th><td>%s<span class="tag">%s</span></td><td>%s</td></tr>'
                   % (t(name), value, t(tag), t(basis)))
    out.append('</tbody></table>')
    return '\n'.join(out)


def receipt(lines):
    out = ['<div class="receipt">']
    for name, value, strong in lines:
        out.append('<div class="receipt-row%s"><span>%s</span><span>%s</span></div>'
                   % (' receipt-sum' if strong else '', t(name), value))
    out.append('</div>')
    return '\n'.join(out)


def funnel(steps):
    """steps: (count in thousands, label, note)."""
    out = ['<ol class="funnel">']
    for n, (count, label, note) in enumerate(steps):
        if count > 0:                                  # two significant figures: these are targets
            unit = 10 ** (math.floor(math.log10(count)) - 1)
            count = unit * round(count / unit)
        out.append('<li class="funnel-step" style="--i:%d"><b class="funnel-n">%s</b>'
                   '<span class="funnel-name">%s</span><span class="funnel-note">%s</span></li>'
                   % (n, thousands(count), t(label), note))
    out.append('</ol>')
    return '\n'.join(out)


def calc(route, p, i):
    """A what-if for one month, seeded with the model's 2028 values."""
    fixed = (p['pm'][i] * p['pc'][i] / 1000 + p['mkt'][i] + p['tech'][i] + p['legal'][i]
             + p['office'][i] + (p['extra'][i] if route == 'a' else 0)) / 12
    fixed = 5 * round(fixed / 5)
    if route == 'b':
        controls = [
            ('n', 'Orders a month', 5000, 400000, 2500, 2500 * round(p['orders'][i] * 1000 / 12 / 2500), ''),
            ('v', 'Average order, dinars', 15000, 60000, 1000, p['aov_iqd'][i], ''),
            ('r', 'Commission', 4, 12, 0.5, 100 * p['comm'], '%'),
            ('f', 'Team, marketing and running costs a month', 20, 600, 5, fixed, 'K'),
        ]
        outs = [('income', 'Commission'), ('back', 'Points back to users'),
                ('ops', 'Payments, returns and fraud'), ('fixed', 'Team, marketing, running costs')]
        even = 'orders a month'
    else:
        controls = [
            ('n', 'Active wallets', 10000, 1500000, 5000, 5000 * round(p['wal'][i] * 1000 / 5000), ''),
            ('v', 'Paid per wallet a month, dinars', 40000, 400000, 5000, 5000 * round(p['wvol'][i] * FX / 5000), ''),
            ('r', 'Fee on payments', 0.4, 1.5, 0.05, 100 * p['fee'], '%'),
            ('f', 'Team, marketing and running costs a month', 50, 800, 5, fixed, 'K'),
        ]
        outs = [('income', "Sumer's share of fees"), ('back', 'Coin-back to users'),
                ('fixed', 'Team, marketing, running costs')]
        even = 'active wallets'
    out = ['<div class="calc" data-calc="%s" data-fx="%d" data-rew="%s" data-ops="%s" data-share="%s">'
           % (route, FX, p['rew'], p['ops'], p['share'][i]), '<div class="calc-in">']
    for key, label, lo, hi, step, value, unit in controls:
        out.append('<label class="calc-row"><span class="calc-label">%s</span>'
                   '<output class="calc-val" data-unit="%s"></output>'
                   '<input type="range" data-k="%s" min="%s" max="%s" step="%s" value="%s"></label>'
                   % (t(label), unit, key, lo, hi, step, '%g' % value))
    out.append('</div><div class="calc-out" aria-live="polite">')
    for key, label in outs:
        out.append('<div class="calc-line"><span>%s</span><b data-o="%s">%s</b></div>' % (t(label), key, DASH))
    out.append('<div class="calc-result"><span>%s</span><b data-o="result">%s</b></div>' % (t('Result for the month'), DASH))
    out.append('<div class="calc-meter" aria-hidden="true"><span class="calc-meter-fill" data-o="meter"></span></div>')
    out.append('<p class="calc-even" data-o="even" data-noun="%s"></p>' % t(even))
    out.append('</div></div>')
    return '\n'.join(out)


# ---------- build ----------

def model(lang):
    global LANG
    LANG = lang
    frag, fig, results = {}, {}, {}
    licence = LICENCE_IQD / FX / 1000
    for route, p in ROUTES.items():
        rows = run(p)
        s = summary(rows)
        results[route] = (rows, s)
        frag[route + '-cols'] = cols_chart(rows, s['first'])
        frag[route + '-cash'] = line_chart(
            [(t('Route ' + route.upper()), 'plan', [r['cum'] for r in rows])],
            t('Cash, counted from zero at the start of 2027'),
            t('The gold dot is the lowest point: %s at the end of %d. That is the funding the base case '
              'needs before the route pays its own way.') % (money(s['low']), s['low_year']))
        frag[route + '-pl'] = pl_table(route, rows)
        frag[route + '-costbars'] = cost_bars(route, rows)
        frag[route + '-calc'] = calc(route, p, 1)
        two = p['mkt'][0] + p['mkt'][1]
        frag[route + '-mktbars'] = bars([(name, share * two) for name, share in p['mkt_split']])
        fig[route + '.mkt2'] = money(two)
        fig[route + '.low'] = money(-s['low'])
        fig[route + '.lowyear'] = str(s['low_year'])
        fig[route + '.first'] = str(s['first']) if s['first'] else t('after 2031')
        fig[route + '.rew5'] = money(s['rew5'])
        fig[route + '.spend5'] = money(s['spend5'])
        fig[route + '.rev5'] = money(s['rev5'])
        fig[route + '.cum31'] = money(rows[-1]['cum'])
        for r in rows:
            y = str(r['year'])[2:]
            fig['%s.need%s' % (route, y)] = money(max(0.0, -r['net']))
            fig['%s.spend%s' % (route, y)] = money(r['cost'] + r['rew'])
            fig['%s.rev%s' % (route, y)] = money(r['rev'])
            fig['%s.rew%s' % (route, y)] = money(r['rew'])
            fig['%s.net%s' % (route, y)] = money(r['net'])
            fig['%s.heads%s' % (route, y)] = '%d' % round(r['heads'])
        fig[route + '.need2930'] = money(-sum(r['net'] for r in rows[2:4]))
        fig[route + '.need2830'] = money(-sum(r['net'] for r in rows[1:4]))
        fig[route + '.need2728'] = money(-sum(r['net'] for r in rows[:2]))

    a, b = ROUTES['a'], ROUTES['b']
    fig['licence'] = money(licence)
    fig['fx'] = format(int(FX), ',')
    fig['a.total'] = money(-results['a'][1]['low'] + licence)

    # Route B: one order, the first-year funnel, cost of a new buyer
    order = b['aov_iqd'][0]
    comm = order * b['comm']
    back = comm * b['rew']
    ops = order * b['ops']
    left = comm - back - ops
    frag['b-unit'] = receipt([
        ('Average order', t('%s IQD') % iqd(order), False),
        (t('Commission at %s') % pct(100 * b['comm']), iqd(comm), False),
        ('Points back, a quarter of it', iqd(back), True),
        ('Payments, returns and fraud', iqd(ops), False),
        ('Left for the team and marketing', iqd(left), False)])
    buyers = b['orders'][0] / b['buyer_orders']
    cac = b['mkt'][0] / buyers
    fig['b.unitleft'] = cents(left / FX)
    fig['b.cac'] = cents(cac)
    fig['b.payorders'] = '%d' % math.ceil(cac / (left / FX))
    frag['b-funnel'] = funnel([
        (buyers / 0.25 / 0.04, 'people reached', t('in the launch city, on social apps')),
        (buyers / 0.25, 'installs', t('4% of those reached')),
        (buyers, 'first orders', t('25% of installs')),
        (b['orders'][0], 'delivered orders', t('%d orders per buyer in the year') % b['buyer_orders'])])

    # Route A: one wallet-month, the 2028 funnel, cost of an active wallet
    paid = a['wvol'][1] * FX
    fee = paid * a['fee']
    prov = fee * (1 - a['share'][1])
    cback = fee * a['rew']
    wleft = fee - prov - cback
    frag['a-unit'] = receipt([
        ('Paid through one active wallet in a month', t('%s IQD') % iqd(paid), False),
        (t('Fee at %s') % pct(100 * a['fee']), iqd(fee), False),
        ("The provider's and agents' share", iqd(prov), False),
        ('Coin-back, a quarter of the fee', iqd(cback), True),
        ('Left for the team and marketing', iqd(wleft), False)])
    active_end = a['gate2']                         # the Gate 2 target for the end of 2028
    registered = active_end / a['active_share']
    wcac = (a['mkt'][0] + a['mkt'][1]) / active_end
    fig['a.unitleft'] = cents(wleft / FX)
    fig['a.cac'] = cents(wcac)
    fig['a.payback'] = '%d' % round(wcac / (wleft / FX))
    frag['a-funnel'] = funnel([
        (registered, 'wallets registered', t('by the end of 2028')),
        (registered * 0.7, 'identity checked', t('70% finish the check')),
        (registered * 0.45, 'first top-up', t('45% put dinars in')),
        (active_end, 'active in a month', t('%d%% of registered') % round(100 * a['active_share']))])

    frag['b-assume'] = assume_table([
        ('Exchange rate', t('%s IQD to the dollar') % fig['fx'],
         'The official rate for the public since 7 October 2026. Exchange shops sell near 1,670.', 'checked'),
        ('Average order', t('%s IQD in 2027, up 1,000 a year') % iqd(b['aov_iqd'][0]),
         t('About $%d. No public figure for Iraq was found.') % round(b['aov_iqd'][0] / FX), 'assumed'),
        ('Commission', t('%s of the order') % pct(100 * b['comm']),
         'Regional marketplaces are reported to charge 5% to 20% by category.', 'reported'),
        ('Points back', t('%s of commission') % pct(100 * b['rew']),
         'The building-stage rule on this page. The 50% stage starts the year after the first profit.', 'plan rule'),
        ('Payments, returns and fraud', t('%s of sales') % pct(100 * b['ops']),
         'ZainCash publishes 0.6% to 1% for its merchant gateway. The rest covers refunds and refused parcels.', 'assumed'),
        ('Delivery', t('%s IQD kept per order from 2028') % iqd(b['deliv_iqd'][1]),
         'The buyer pays the courier. Couriers charge 5,000 to 8,000 IQD between provinces.', 'assumed'),
        ('Ads and store tools', t('0.5% of sales in 2028, 1.5% from 2030'),
         'Sold to merchants from Phase 2.', 'assumed'),
        ('Wallet, from mid 2029', t('%s fee, of which Sumer keeps %d%%') % (pct(100 * b['fee']), round(100 * b['share'][2])),
         'Run as a licensed provider\'s agent. The provider sets the split.', 'assumed'),
        ('Team cost', t('$%s a person a month in 2027, up $100 a year') % format(b['pc'][0], ','),
         'Includes the employer\'s 12% social security. One salary survey puts a software engineer\'s median pay near $1,260 a month.', 'reported'),
        ('Tax', t('15% of profit'),
         'Iraq\'s corporate income tax rate. No relief for earlier losses is counted.', 'checked'),
    ])
    frag['a-assume'] = assume_table([
        ('Exchange rate', t('%s IQD to the dollar') % fig['fx'],
         'The official rate for the public since 7 October 2026. Exchange shops sell near 1,670.', 'checked'),
        ('Fee on payments', t('%s of the amount') % pct(100 * a['fee']),
         'ZainCash publishes 0.6% for companies and 1% for small merchants. M-PESA earned 0.60% on chargeable payments in its last year.', 'assumed'),
        ('Sumer\'s share of the fee', t('%d%% as an agent, %d%% under its own licence')
         % (round(100 * a['share'][0]), round(100 * a['share'][4])),
         'The provider sets the agent split. Own agents and banks still take a part after the licence.', 'assumed'),
        ('Coin-back', t('%s of the fee') % pct(100 * a['rew']),
         'The building-stage rule on this page. The 50% stage starts the year after the first profit.', 'plan rule'),
        ('Paid per active wallet', t('$%d a month in 2027, $%d by 2031') % (a['wvol'][0], a['wvol'][4]),
         'ZainCash users averaged about 35 transactions each in 2024.', 'assumed'),
        ('Wallets active in a month', t('%d%% of those registered') % round(100 * a['active_share']),
         'GSMA counts 25.7% of the world\'s mobile money accounts as active in a month.', 'assumed'),
        ('Marketplace, from 2029', t('%s commission') % pct(100 * a['comm']),
         'The same order economics as Route B.', 'assumed'),
        ('Team cost', t('$%s a person a month in 2027') % format(a['pc'][0], ','),
         'Compliance and payments staff cost more. Includes the employer\'s 12% social security.', 'reported'),
        ('Tax', t('15% of profit'),
         'Iraq\'s corporate income tax rate. No relief for earlier losses is counted.', 'checked'),
        ('Licence capital', t('10 billion IQD, about %s') % fig['licence'],
         'Held as capital for an own licence. It is not spent, so it sits outside the table below.', 'checked'),
    ])

    frag['b-sens'] = sens_table([
        ('Base case', b),
        ('Commission of 6%, not 8%', vary(b, comm=0.06)),
        ('Orders 20% smaller in value', vary(b, aov_iqd=times(0.8))),
        ('Marketing costs 50% more', vary(b, mkt=times(1.5))),
        ('Half the orders, same spending', vary(b, orders=times(0.5), wal=times(0.5))),
        ('Half the orders, spending cut at the gates',
         vary(b, orders=times(0.5), wal=times(0.5), pm=times(0.85), mkt=times(0.7))),
    ])
    frag['a-sens'] = sens_table([
        ('Base case', a),
        ('The provider takes half the fee', vary(a, share=[0.5, 0.5, 0.5, 0.6, 0.7])),
        ('Fee of 0.6%, not 0.8%', vary(a, fee=0.006)),
        ('Marketing and incentives cost 50% more', vary(a, mkt=times(1.5))),
        ('Half the wallets and orders, same spending', vary(a, wal=times(0.5), orders=times(0.5))),
        ('Half the wallets and orders, spending cut at the gates',
         vary(a, wal=times(0.5), orders=times(0.5), pm=times(0.85), mkt=times(0.7), extra=times(0.7))),
    ])
    slow_b = summary(run(vary(b, orders=times(0.5), wal=times(0.5), pm=times(0.85), mkt=times(0.7))))
    slow_a = summary(run(vary(a, wal=times(0.5), orders=times(0.5), pm=times(0.85), mkt=times(0.7),
                              extra=times(0.7))))
    fig['b.slowlow'] = money(-slow_b['low'])
    fig['a.slowlow'] = money(-slow_a['low'])

    ra, rb = results['a'][0], results['b'][0]
    frag['x-cash'] = line_chart(
        [(t('Route A'), 'a', [r['cum'] for r in ra]), (t('Route B'), 'b', [r['cum'] for r in rb])],
        t('Cash, counted from zero at the start of 2027'),
        t('Each line is the money a route has used up after its revenue, rewards and tax. '
          'Gold dots mark the lowest points. Route A\'s licence capital is not in the line.'))
    return frag, fig, results


def build():
    root = pathlib.Path(__file__).resolve().parent.parent
    for lang, prefix in (('en', ''), ('ar', 'ar/')):
        frag, fig, results = model(lang)
        write_pages(root, prefix, frag, fig)
    if MISSING:
        sys.exit('No Arabic in model/ar.py for:\n  ' + '\n  '.join(sorted(MISSING)))
    report(*model('en')[::2])


def write_pages(root, prefix, frag, fig):
    used = set()
    for page in ('index.html', 'route-a.html', 'route-b.html'):
        page = prefix + page
        path = root / page
        if not path.exists():
            continue
        html = path.read_text(encoding='utf-8')

        def block(m):
            name = m.group(1)
            if name not in frag:
                sys.exit('%s: no model block named %s' % (page, name))
            used.add(name)
            return '<!--model:%s-->\n%s\n<!--/model:%s-->' % (name, frag[name], name)

        def figure(m):
            if m.group(2) not in fig:
                sys.exit('%s: no model figure named %s' % (page, m.group(2)))
            return m.group(1) + fig[m.group(2)] + m.group(4)

        html = re.sub(r'<!--model:([\w-]+)-->.*?<!--/model:\1-->', block, html, flags=re.S)
        html = re.sub(r'(<span data-m="([\w.]+)">)(.*?)(</span>)', figure, html, flags=re.S)
        path.write_text(html, encoding='utf-8')
    unused = sorted(set(frag) - used)
    if unused:
        print('Blocks not placed on any %spage: %s' % (prefix, ', '.join(unused)))


def report(frag, results):

    for route in ('b', 'a'):
        rows, s = results[route]
        print('Route %s: lowest cash %s (end of %d), first profitable year %s'
              % (route.upper(), money(s['low']), s['low_year'], s['first']))
        for r in rows:
            print('  %d  revenue %-7s costs %-7s rewards %-7s result %-8s cash %s'
                  % (r['year'], money(r['rev']), money(r['cost']), money(r['rew']),
                     money(r['net']), money(r['cum'])))


if __name__ == '__main__':
    build()
