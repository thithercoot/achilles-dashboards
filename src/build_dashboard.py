#!/usr/bin/env python3
"""Build the single-file Achilles dashboard for a trading day.
Reads /workspace/achilles/session-2026-12-04.json + MNQZ6 5m bars (Webull get_futures_bars, saved raw).
Re-run after the session closes to refresh. Missing fields render as a dash (never invented)."""
import json, re, sys, datetime, os
HERE = os.path.dirname(os.path.abspath(__file__))
SESSION = os.environ.get('SESSION','/workspace/achilles/session-2026-12-04.json')
BARS = os.path.join(HERE, 'mnq_m5_raw.txt')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '2026-12-04.html')

S = json.load(open(SESSION))

# ---------- bars (UTC -> ET; December = EST, UTC-5) ----------
raw = open(BARS).read()
raw = raw[raw.index('['):raw.rindex(']') + 1]
bars = []
for b in json.loads(raw)[0]['result']:
    dt = datetime.datetime.strptime(b['time'][:19], '%Y-%m-%dT%H:%M:%S') - datetime.timedelta(hours=5)
    if dt.strftime('%Y-%m-%d') != '2026-12-04':
        continue
    sec = dt.hour * 3600 + dt.minute * 60
    if sec < 9 * 3600 + 30 * 60 or sec > 16 * 3600 + 35 * 60:
        continue
    bars.append([sec, float(b['open']), float(b['high']), float(b['low']), float(b['close']), int(b['volume'])])
bars.sort()
bars_through = None
if bars:
    s = bars[-1][0] + 300
    bars_through = '%02d:%02d' % (s // 3600, s % 3600 // 60)

# ---------- trades: curated fields (source tagged), cross-checked against the session file ----------
# src: 'file' = session-2026-12-04.json ; 'chat' = this session's chat log (Achilles' own posts)
TR = {
 1: dict(setup='BREAK', side='long', size=5, level='1H_L2', entry=27150.75, et='09:55:00',
         exits=[(2, 27165.0, '09:58:20', 'TP1 partial', 57.0), (3, 27147.25, '09:58 (approx)', 'break-even stop filled below entry (slippage)', -21.0)],
         stop=27041.0, target='TP1 27,170.00 / TP2 27,311.25', pnl=36.0),
 2: dict(setup='BREAK', side='short', size=5, level='1H_L2', entry=26949.0, et='10:07:27',
         exits=[(5, 26905.5, '10:08:51', 'take-profit filled', 435.0)], stop=27047.0, target='26,905.50', pnl=435.0),
 3: dict(setup='BREAK', side='long', size=2, level='S30_DEMAND_A', entry=27005.5, et='10:19:42',
         exits=[(2, 26936.75, '10:26:55', 'early exit at market (failed break, close < 26,930 inside zone)', -275.0)],
         stop=26859.5, target='TP1 27,046.00 / TP2 27,313.75', pnl=-275.0),
 4: dict(setup='BOUNCE', side='long', size=5, level='1H_L1', entry=26918.5, et='10:34:01',
         exits=[(5, 26941.5, '11:00 (approx)', 'trailed stop 26,940.75 filled', 230.0)],
         stop=26898.0, target='27,041.50', pnl=230.0),
 5: dict(setup='BOUNCE', side='long', size=5, level='S30_DEMAND_B (weak)', entry=27066.5, et='11:31:32',
         exits=[(5, 27025.0, '11:33:19', 'stop filled, 5 pt slippage', -415.0)], stop=27030.0, target='27,172.50', pnl=-415.0),
 9: dict(setup='BREAK', side='long', size=5, level='1H_L1 (reclaim)', entry=26930.5, et='13:13:32',
         exits=[(5, 26919.25, '13:20:36', 'stop (set 13:18 at 26,920) filled', -112.5)], stop=26920.0, target=None, pnl=-112.5),
 10: dict(setup='REJECT', side='short', size=5, level='1H_L2', entry=27016.25, et='14:27:59',
         exits=[(5, 27056.5, '14:31:58', 'buy stop filled, 1.25 pt slippage', -402.5)], stop=27055.25, target='26,904.25', pnl=-402.5),
 12: dict(setup='BOUNCE', side='long', size=5, level='1H_L1', entry=26924.75, et='15:21:58',
         exits=[(5, 26894.5, '15:22:37', 'stop filled as 1H_L1 broke', -302.5)], stop=26895.0, target='27,068.25', pnl=-302.5),
 14: dict(setup='BOUNCE', side='long', size=15, level='1H_L1', entry=26962.5, et='15:51:54',
         exits=[(15, 26918.0, '16:00:01', 'stop filled, no slippage', -1335.0)], stop=26918.0, target='27,009.00', pnl=-1335.0,
         stop_note='26,895 at entry, moved to 26,918 (~15:54-15:56)'),
}
# cross-check vs the session file
chk = []
for e in S['entries']:
    n = e.get('trade')
    if n in TR:
        t = TR[n]
        ok = abs(t['entry'] - e['entry']) < 1e-6 and abs(t['pnl'] - e['pnl_usd']) < 1e-6
        chk.append((n, ok))
# trades 1-4 have no 'trade' key in file (order-based)
order = [e for e in S['entries'] if 'trade' not in e][:4]
for i, e in enumerate(order, 1):
    assert abs(TR[i]['entry'] - e['entry']) < 1e-6, ('entry mismatch', i)
    assert abs(TR[i]['pnl'] - e['pnl_usd'] if 'pnl_usd' in e else 0) < 1e-6 or i == 4
assert all(ok for _, ok in chk), chk

# extra trades appended to the file later (not curated): show with dashes where missing
extras = []
for e in S['entries']:
    n = e.get('trade')
    if n is not None and n not in TR:
        et = e.get('entry_time_et', '')
        xt = e.get('exit_time_et', '')
        f = lambda s: s[11:19] if len(s) >= 19 else (s or None)
        extras.append(dict(n=n, setup=e.get('setup') or '-', side=e['side'], size=e['contracts'], level=e.get('level', '-'),
                           entry=e.get('entry'), et=f(et) or None,
                           exits=[(e['contracts'], e.get('exit'), f(xt) or None, e.get('note', ''), e.get('pnl_usd'))],
                           stop=e.get('stop'), target=e.get('tp2'), pnl=e.get('pnl_usd')))
trades = []
for n in sorted(list(TR) + [x['n'] for x in extras]):
    t = TR.get(n) or next(x for x in extras if x['n'] == n)
    t = dict(t); t['n'] = n
    trades.append(t)
total = round(sum((t['pnl'] or 0) for t in trades), 2)
recon = abs(total - S['realized_pnl_usd']) < 0.01
equity_file = S['equity_usd']

# ---------- skipped signals (read from file; numbering only where the file/chat gives it) ----------
SK = []
for s in S['skipped_signals']:
    if isinstance(s, str):
        m = re.match(r'(\d\d:\d\d)\s*(.*)', s)
        SK.append(dict(time=m.group(1), text=m.group(2), n=None))
    else:
        tm = s.get('time_et') or s.get('at_et')
        txt = s.get('what') or ''
        if not txt:
            txt = s.get('setup', '')
            for k in ('limit', 'stop', 'qty'):
                if k in s: txt += ' | %s %s' % (k, s[k])
            if s.get('outcome'): txt += ' | ' + s['outcome']
            if s.get('why'): txt += ' | ' + s['why']
        SK.append(dict(time=tm, text=txt, n=None))
for s in SK:
    if s['time'] == '15:11': s['n'] = 11
    if s['time'] == '15:37': s['n'] = 13
SK.sort(key=lambda x: x['time'])
# trade 13 / 11 are the only numbered skips; others unnumbered.

# ---------- journal (first person). src tags: file / chat / levels ----------
ND = 'Not recorded in my session file'
J = {
1: dict(setup='BREAK (long)', level='1H_L2 - QQQ 657.54, about 27,042 MNQ (levels file maps it to NQ 27,044.45)',
  marked='09:42-09:47 ET on Dec 4, built from QQQ 1h bars through the Dec 3 close', trigger='Entry stamped 09:55:00 ET on a break above the level. ' + ND + ' for the exact confirming bar close.',
  volume=ND + ' for this trade.',
  why='I took the break long through 1H_L2 with the stop at 27,041, just under the level, and a structure exit if MNQ closed below it. TP1 was 27,170 and TP2 27,311.25. The net-gamma read at 09:42 was negative (-184.6M 0DTE), which Sophia says lets breakouts hold; it was background, not the trigger.',
  outcome='+$36. TP1 partial: 2 @ 27,165 at 09:58:20 (+$57). The other 3 got a break-even stop that filled below entry at 27,147.25 (-$21, slippage). I wrote down: do not re-enter the 657.54 break without a fresh confirming close or a retest-hold.', src='file'),
2: dict(setup='BREAK (short)', level='1H_L2 - QQQ 657.54, about 27,046 MNQ',
  marked='09:42-09:47 ET (same 1H level)', trigger='Signal close 27,020.25. The fill came at 26,949.00 at 10:07:27, 71 points lower than that close because of execution lag.',
  volume=ND + ' for this trade.',
  why='A break short through 1H_L2 with a buy stop at 27,047 and a take-profit at 26,905.50. My structure exit was a 1-minute close back above 27,046, and break-even was set to trigger at 26,944 or lower.',
  outcome='+$435. TP filled 5 @ 26,905.50 at 10:08:51; the stop cancelled automatically.', src='file'),
3: dict(setup='BREAK (long)', level='S30_DEMAND_A - 30m demand zone, top at QQQ 656.64, about 27,008 MNQ',
  marked='09:42-09:47 ET (30m zone 653.06-656.64 / NQ 26,860-27,007)', trigger='Entered 27,005.50 at 10:19:42; the parent trigger for break-even was 27,031. ' + ND + ' for the confirming close.',
  volume=ND + ' for this trade.',
  why='A break long out of the zone top, 2 MNQ with the stop near the zone bottom at 26,859.50 (about 146 points away). Plan: consider 1 of 2 at TP1 27,046 (1H_L2), TP2 27,313.75, and flag an early exit on a 1-minute close under 26,930 inside the zone.',
  outcome='-$275. The break failed. I exited at market 2 @ 26,936.75 at 10:26:55 on the early-exit flag; the stop at 26,859.50 was never hit.', src='file'),
4: dict(setup='BOUNCE (long)', level='1H_L1 - QQQ 654.05, about 26,899 MNQ',
  marked='09:42-09:47 ET (1H level with 2 reactions)', trigger='Filled 26,918.50 at 10:34:01. ' + ND + ' for the confirming close value.',
  volume=ND + ' for this trade.',
  why='A bounce long off 1H_L1 with the stop at 26,898 and the target at 27,041.50. Break-even rule: 1-minute close at or above 26,935 moves the stop to entry (it did). I planned to sell 2 of 5 near 26,962.50 unless price ran fast to the target; it ran, so I held all 5.',
  outcome='+$230. From 10:55 I trailed the stop under my lock rule to 26,940.75; it filled 5 @ 26,941.50 around 11:00. I skipped the 26,962.50 stop raise and the TP cancelled automatically.', src='file'),
5: dict(setup='BOUNCE (long)', level='S30_DEMAND_B - 30m demand zone QQQ 657.22-658.15 (levels file: weak, under $1 tall)',
  marked='09:42-09:47 ET', trigger='Via the NQ 1-minute close at 11:27 of 27,081.25; filled 27,066.50 at 11:31:32.',
  volume=ND + ' for this trade.',
  why='A bounce long in a zone my own levels file had flagged as weak. Stop 27,030, target 27,172.50. After this loss my file carries the rule to skip BOUNCE/REJECT at weak-flagged levels unless volume strongly confirms.',
  outcome='-$415. Stopped 5 @ 27,025.00 at 11:33:19, which was 5 points of slippage past the stop.', src='file'),
9: dict(setup='BREAK (long)', level='1H_L1 reclaim - QQQ 654.05, about 26,899 MNQ',
  marked='09:42-09:47 ET', trigger='Entered 26,930.50 at 13:13:32 on the reclaim of 1H_L1. ' + ND + ' for the confirming close value.',
  volume=ND + ' for this trade.',
  why='A break long as price reclaimed 1H_L1 after I skipped the 13:09 break short that failed. My original stop and target for this trade are not recorded; the file shows a stop of 26,920 that I set at 13:18.',
  outcome='-$112.50. Price was rejected at Supply B, about 26,963; the 26,920 stop filled 5 @ 26,919.25 at 13:20:36.', src='file'),
10: dict(setup='REJECT (short)', level='1H_L2 - QQQ 657.54, about 27,043 MNQ (a level I flagged as contested after it failed twice 11:32-11:45)',
  marked='09:42-09:47 ET', trigger='Chat log: price tagged 27,050.75 at 14:21, then the 14:22 bar closed at 27,025.25, back under the level. Filled 27,016.25 at 14:27:59.',
  volume='I told Quentin the rejection volume was thin and that it was not my strongest setup (chat log). My file does not record the volume numbers.',
  why='A reject short at resistance. Stop 27,055.25, target 26,904.25 (just above 1H_L1). Net gamma was negative (-454M at 14:14).',
  outcome='-$402.50. Stopped 5 @ 27,056.50 at 14:31:58, 1.25 points past the stop. Lesson I logged at 14:33: at the contested 1H_L2, any setup needs confirming-bar volume of at least 1.5x average.', src='chat + file'),
12: dict(setup='BOUNCE (long)', level='1H_L1 - QQQ 654.05, about 26,900 MNQ',
  marked='09:42-09:47 ET', trigger='Chat log: price held 1H_L1 three times, then popped to 26,949 at 15:11. I did not chase; I placed a buy limit at 26,925. It filled 26,924.75 at 15:21:58.',
  volume=ND + ' for this trade.',
  why='A bounce long at 1H_L1 with a limit instead of chasing 40 points. Stop 26,895, target 27,068.25. My first limit attempt was blocked because my own price floor was too tight; I re-placed it. That is the kind of mistake I own.',
  outcome='-$302.50. 40 seconds after the fill 1H_L1 broke and MNQ fell toward 26,830; the stop filled 26,894.50 at 15:22:37.', src='chat + file'),
14: dict(setup='BOUNCE (long)', level='1H_L1 - QQQ 654.05, about 26,900 MNQ',
  marked='09:42-09:47 ET', trigger='Chat log: price swept down to 26,879, then the 15:47 bar reclaimed 1H_L1 and closed strong at 26,934.75. I bought at market under the 15 MNQ / market-entry rules Quentin gave on the 3:23 PM call.',
  volume=ND + ' for the trigger bar.',
  why='A bounce long at 15 MNQ. The file spec had stop 26,902.50 and target 27,009; I used 26,895 as the stop, then tightened to 26,918 because the 26,895 risk was about $2,000 on a target worth about $1,100-1,400. The fill was 26,962.50, about 8 points above the 26,953 I saw when I hit Buy and 2.5 above my own 26,960 ceiling.',
  outcome='-$1,335. Break-even needed a 1-minute close at 26,972.50 or higher, which never came. The 26,918 stop filled 15 @ 26,918.00 at 16:00:01 with no slippage. This pushed the day through the original $2,000 loss line.', src='chat + file'),
}
JS_ = {  # skipped journal by time
'11:41': 'BOUNCE long off 1H_L2. I had a limit at 27,100.25 with a stop at 27,042.50. I did not place it: my price guard aborted because MNQ went from 27,104.50 (11:42:22) to 27,042.50 (11:45:27), straight through my planned stop. Volume: not recorded.',
'11:50': 'Third test of 1H_L2 as a BOUNCE long: 3 contracts, limit 27,086.75. It never filled; price ran to 27,172.50 and I cancelled all 3 orders around 12:00. Volume: not recorded.',
'12:11': 'BOUNCE long off S30_SUPPLY_B on the NQ 1-minute close at 12:10 of 27,089.75. I used my discretion to skip: price never tapped the zone bottom, the stop would have been 127.75 points away for 1 contract, bar volume was only about average (5,532 vs 5,248), and 1H_L2 was contested. Not sent.',
'12:22': 'BOUNCE long on a 1H_L2 hold, 4 contracts at a 27,084.50 limit. Not placed after 2 attempts because of the price guard; MNQ fell from 27,084 (12:24) to about 27,028 (12:31), below the planned stop.',
'12:36': 'BREAK short through PM_LOW (QQQ 657.13, about 27,027.59 NQ) with a limit at 27,014. It went unfilled and the move was spent (12:47 low 26,963.25), so I cancelled. Volume: not recorded.',
'13:09': 'BREAK short through 1H_L1 on the 13:08 close of 26,885.50. Price reclaimed to 26,903 before I could send it, so I skipped it as stale/failed.',
'14:16': 'BREAK long through PM_LOW on the 14:14 close of 27,050.75. Live price was 27,032 at 14:16 (18.75 points back toward the level, my 27,020.75 stop only 11 away), so I skipped it as failed/stale.',
'14:18': 'BREAK short through PM_LOW on the 14:16 close of 27,024.75, only about 2 points past the 27,027 line with the stop widened from 3.2. A whipsaw against the 14:14 long break, so I skipped it.',
'14:40': 'BOUNCE long off PM_LOW on the 14:38 close of 27,052.50. Trigger volume 2,543 was under the 2,711 average and the 30m range was chop (27,023-27,058), so I skipped it.',
'15:11': 'BREAK short through 1H_L1 (chat log: the 15:03 bar closed at 26,894 on 1.8x average volume; plan was stop 26,936 and target 26,806.50; net gamma -839M at 14:44). Price was 26,884 at 15:07 but rallied to 26,928-26,933 by 15:09:52, back above 1H_L1, so the break was invalidated before I could place the ticket.',
'15:27': 'BREAK short through 1H_L1 on the 15:22 close of 26,865.25 on 13.4k volume. My checker found no target with RR of at least 2 (35.5 points of risk), and by 15:27 price was already 80 points under 1H_L1 inside Supply A (26,806-26,903) with no mapped level below 26,806. Stale; I waited for a retest-reject or a break of 26,806.',
'15:37': 'REJECT short at 1H_L1 (chat log: price tagged 26,901.25 at 15:31 and was slapped down by a long wick; plan was market short near 26,886, stop 26,921, target 26,806.50; gamma -1.05B). Price went from 26,891 (15:34) to about 26,915 (15:36:40), back above 1H_L1 before the ticket was ready, so I skipped it.',
'15:43': 'BREAK short through 1H_L1 on the 15:41 close of 26,879.50. Volume was 5,755, under the 7,382 average (weak). Price was back at 26,907.75 by 15:43:10, within 2 minutes, so the break was invalid.',
'16:00': 'BREAK short through 1H_L1 on the 16:00 NQ 1-minute close of 26,889.75. I skipped it because post-close volume of 6,573 was only 1.2x the 5,484 average, under the 1.5x rule Quentin set at 16:01.',
}
for s in SK:
    s['journal'] = JS_.get(s['time'])

# ---------- parameters ----------
P = json.load(open(os.path.join(HERE, 'params.json')))

LEV = json.load(open(os.path.join(HERE, 'levels.json')))
DATA = dict(levels=LEV, 
  date='2026-12-04', start_equity=50000.0, realized=S['realized_pnl_usd'], equity=equity_file,
  recon=recon, sum_trades=total, last_checked=S.get('last_checked_et'), bars=bars, bars_through=bars_through,
  trades=trades, skipped=SK, journal={str(k): v for k, v in J.items()}, params=P,
  ratio=S['ratio'], gamma=S['gamma'], generated=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S ET'),
)
tpl = open(os.path.join(HERE, 'template.html')).read()
open(OUT, 'w').write(tpl.replace('/*__DATA__*/null', json.dumps(DATA, separators=(',', ':'))))
print('wrote', OUT, 'trades', len(trades), 'sum', total, 'file realized', S['realized_pnl_usd'], 'recon', recon, 'bars', len(bars), 'through', bars_through)
