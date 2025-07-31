from datetime import datetime, time
from ta.momentum import RSIIndicator
from ta.trend import MACD, SMAIndicator, EMAIndicator

def calcular_features_dinamicas(df, params_json):
    features = params_json.get('features', {})
    # Triple RSI
    triple_rsi = features.get('triple_rsi', {})
    if triple_rsi.get('enabled', False):
        periods = triple_rsi.get('periods', [6, 14, 21])
        for p in periods:
            df[f'rsi_{p}'] = RSIIndicator(close=df['close'], window=p).rsi()
    # MACD
    macd_cfg = features.get('macd', {})
    if macd_cfg.get('enabled', False):
        fast = macd_cfg.get('fast', 12)
        slow = macd_cfg.get('slow', 26)
        signal = macd_cfg.get('signal', 9)
        macd_ind = MACD(close=df['close'], window_slow=slow, window_fast=fast, window_sign=signal)
        df['macd'] = macd_ind.macd()
        df['macd_signal'] = macd_ind.macd_signal()
        df['macd_diff'] = macd_ind.macd_diff()
    # SMA
    sma_cfg = features.get('sma', {})
    if sma_cfg.get('enabled', False):
        windows = sma_cfg.get('windows', [9, 21, 50])
        for w in windows:
            df[f'sma_{w}'] = SMAIndicator(close=df['close'], window=w).sma_indicator()
    # EMA
    ema_cfg = features.get('ema', {})
    if ema_cfg.get('enabled', False):
        windows = ema_cfg.get('windows', [20])
        for w in windows:
            df[f'ema_{w}'] = EMAIndicator(close=df['close'], window=w).ema_indicator()
    # Retornos
    returns_cfg = features.get('returns', {})
    if returns_cfg.get('enabled', False):
        w = returns_cfg.get('window', 1)
        df[f'ret_{w}'] = df['close'].pct_change(w)
    # Volatilidade
    vol_cfg = features.get('vol', {})
    if vol_cfg.get('enabled', False):
        w = vol_cfg.get('window', 20)
        method = vol_cfg.get('method', 'std')
        if method == 'std':
            df[f'vol_{w}'] = df['close'].rolling(w).std()
        elif method == 'var':
            df[f'vol_{w}'] = df['close'].rolling(w).var()
    return df

def aplicar_filtros_dinamicos(df, filters_cfg):
    now = datetime.now().time()
    # Horário permitido
    horario = filters_cfg.get('horario', {})
    if horario.get('enabled', False):
        start = horario.get('start', '10:15')
        end = horario.get('end', '16:45')
        t0 = time.fromisoformat(start)
        t1 = time.fromisoformat(end)
        if not (t0 <= now <= t1):
            return df, f"🕒 Fora do horário permitido ({start}-{end}). Ignorando candle."
    # Volume mínimo
    volume_cfg = filters_cfg.get('volume', {})
    if volume_cfg.get('enabled', False):
        min_vol = volume_cfg.get('min', 50)
        if df.iloc[-1]['volume'] < min_vol:
            return df, f"📉 Volume ({df.iloc[-1]['volume']}) insuficiente. Ignorando candle."
    # Pavio dominante
    pavio_cfg = filters_cfg.get('pavio', {})
    if pavio_cfg.get('enabled', False):
        corpo = abs(df.iloc[-1]['close'] - df.iloc[-1]['open'])
        pavio_total = df.iloc[-1]['high'] - df.iloc[-1]['low']
        max_pct = pavio_cfg.get('max_pct', 0.2)
        if pavio_total == 0 or corpo / pavio_total < max_pct:
            return df, f"🕯️ Pavio dominante. Ignorando candle."
    # Tendência (simples: MM5 > MM21)
    if filters_cfg.get('tendencia', False):
        mm_curta = df['close'].rolling(window=5).mean().iloc[-1]
        mm_longa = df['close'].rolling(window=21).mean().iloc[-1]
        preco = df.iloc[-1]['close']
        if not (preco > mm_curta > mm_longa):
            return df, "📉 Sem tendência de alta. Ignorando entrada."
    return df, None

