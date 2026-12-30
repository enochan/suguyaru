"""日付の計算。曜日、祝日、営業日（土日と祝日を除く。年末年始や会社の休みは含まない）"""
import datetime, re

D1 = datetime.timedelta(days=1)
WEEK = "月火水木金土日"
FIRST, LAST = 2022, 2099  # 計算に使う決まりが当てはまる年
# 本文の中の日付。2027/1/12（火）、1/12（火）、1/12
TEXT = re.compile(r"(?<![\d/.-])(?:(\d{4})/)?(\d{1,2})/(\d{1,2})(?:（([月火水木金土日])(?:・祝)?）)?(?![\d/])")


def parse(s):
    """YYYY-MM-DD だけを受け付ける。違えば None"""
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return None
    try:
        return datetime.date.fromisoformat(s)
    except ValueError:
        return None


def show(d):
    return f"{d.month}/{d.day}（{WEEK[d.weekday()]}）"


def _base(y):
    def monday(m, n):
        d = datetime.date(y, m, 1)
        return d + D1 * ((-d.weekday()) % 7 + 7 * (n - 1))

    def equinox(m, k):
        return datetime.date(y, m, int(k + 0.242194 * (y - 1980) - (y - 1980) // 4))

    day = datetime.date
    return {day(y, 1, 1): "元日", monday(1, 2): "成人の日", day(y, 2, 11): "建国記念の日", day(y, 2, 23): "天皇誕生日",
            equinox(3, 20.8431): "春分の日", day(y, 4, 29): "昭和の日", day(y, 5, 3): "憲法記念日", day(y, 5, 4): "みどりの日",
            day(y, 5, 5): "こどもの日", monday(7, 3): "海の日", day(y, 8, 11): "山の日", monday(9, 3): "敬老の日",
            equinox(9, 23.2488): "秋分の日", monday(10, 2): "スポーツの日", day(y, 11, 3): "文化の日", day(y, 11, 23): "勤労感謝の日"}


_cache = {}


def holidays(y):
    if not FIRST <= y <= LAST:
        raise ValueError(f"祝日を計算できるのは{FIRST}〜{LAST}年")
    if y not in _cache:
        base = _base(y)
        out = dict(base)
        for d in base:
            if d.weekday() == 6:  # 日曜の祝日は、次の「祝日でない日」が振替休日
                n = d + D1
                while n in base:
                    n += D1
                out[n] = "振替休日"
            if d + D1 * 2 in base and d + D1 not in out:  # 祝日に挟まれた平日
                out[d + D1] = "国民の休日"
        _cache[y] = out
    return _cache[y]


def holiday(d):
    return holidays(d.year).get(d)


def business(d):
    return d.weekday() < 5 and not holiday(d)


def shift(d, n):
    """dの翌営業日を1日目として、n営業日動かす（負なら前へ）"""
    step = D1 if n > 0 else -D1
    for _ in range(abs(n)):
        d += step
        while not business(d):
            d += step
    return d


def off_days(a, b):
    """aからbまで（両端を含む）にある、平日の祝日"""
    out = []
    while a <= b:
        if a.weekday() < 5 and holiday(a):
            out.append(f"{show(a)}{holiday(a)}")
        a += D1
    return out


def report(s, n, today):
    """days コマンドの答え"""
    d = parse(s)
    out = [f"{show(d)}：{holiday(d) or ('営業日' if business(d) else '土日')}"]
    if n and n > 0:
        e = shift(d, n)
        out.append(f"{show(d)}に送り、相手が{n}営業日かけると：{show(e)}に終わる")
        out.append("間の祝日：" + ("、".join(off_days(d, e)) or "なし"))
    if n and n < 0:
        last = d if business(d) else shift(d, -1)  # 締切が休みの日なら、その前の営業日まで
        a, b = shift(last, n), shift(shift(d, -1), n)
        out.append(f"相手が{-n}営業日かけるとき、{show(d)}の前の営業日までに終えるには：{show(b)}までに送る（{b}）")
        out.append(f"{show(d)}の当日に終わればよいなら：{show(a)}までに送る（{a}）")
        out.append("間の祝日：" + ("、".join(off_days(b, d)) or "なし"))
    if d.year > today.year + (today.month > 1):  # 翌年の祝日は、毎年2月に内閣府が発表する
        out.append(f"確認：{d.year}年の祝日はまだ発表されていない。いまの法律からの計算")
    return out


def near(m, base):
    """本文の「1/12」を、基準日にいちばん近い年の日付にする。存在しない日なら None"""
    month, day = int(m[2]), int(m[3])
    c = []
    for y in ([int(m[1])] if m[1] else [base.year - 1, base.year, base.year + 1]):
        try:
            c.append(datetime.date(y, month, day))
        except ValueError:
            pass
    return min(c, key=lambda x: abs(x - base)) if c else None
