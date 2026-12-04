"""150 countries + how each traded market is linked to them (who moves what, and why)."""

_RAW = """
US|United States|NA;CA|Canada|NA;MX|Mexico|NA;GT|Guatemala|CAC;HN|Honduras|CAC;SV|El Salvador|CAC;NI|Nicaragua|CAC
CR|Costa Rica|CAC;PA|Panama|CAC;CU|Cuba|CAC;DO|Dominican Republic|CAC;JM|Jamaica|CAC;TT|Trinidad and Tobago|CAC
BS|Bahamas|CAC;HT|Haiti|CAC;BR|Brazil|SA;AR|Argentina|SA;CL|Chile|SA;CO|Colombia|SA;PE|Peru|SA;VE|Venezuela|SA
EC|Ecuador|SA;BO|Bolivia|SA;PY|Paraguay|SA;UY|Uruguay|SA;GY|Guyana|SA
GB|United Kingdom|EU;DE|Germany|EU;FR|France|EU;IT|Italy|EU;ES|Spain|EU;NL|Netherlands|EU;BE|Belgium|EU;CH|Switzerland|EU
SE|Sweden|EU;NO|Norway|EU;DK|Denmark|EU;FI|Finland|EU;IE|Ireland|EU;PT|Portugal|EU;AT|Austria|EU;GR|Greece|EU
PL|Poland|EU;CZ|Czech Republic|EU;HU|Hungary|EU;RO|Romania|EU;BG|Bulgaria|EU;HR|Croatia|EU;SK|Slovakia|EU
SI|Slovenia|EU;LT|Lithuania|EU;LV|Latvia|EU;EE|Estonia|EU;RS|Serbia|EU;UA|Ukraine|EU;BY|Belarus|EU;LU|Luxembourg|EU
IS|Iceland|EU;CY|Cyprus|EU;MT|Malta|EU;AL|Albania|EU;BA|Bosnia and Herzegovina|EU;MK|North Macedonia|EU;MD|Moldova|EU
RU|Russia|CIS;KZ|Kazakhstan|CIS;UZ|Uzbekistan|CIS;AZ|Azerbaijan|CIS;GE|Georgia|CIS;AM|Armenia|CIS;TM|Turkmenistan|CIS
KG|Kyrgyzstan|CIS;TJ|Tajikistan|CIS
SA|Saudi Arabia|ME;AE|United Arab Emirates|ME;QA|Qatar|ME;KW|Kuwait|ME;OM|Oman|ME;BH|Bahrain|ME;IR|Iran|ME;IQ|Iraq|ME
IL|Israel|ME;TR|Turkey|ME;JO|Jordan|ME;LB|Lebanon|ME;SY|Syria|ME;YE|Yemen|ME
CN|China|ASIA;JP|Japan|ASIA;KR|South Korea|ASIA;KP|North Korea|ASIA;IN|India|ASIA;PK|Pakistan|ASIA;BD|Bangladesh|ASIA
LK|Sri Lanka|ASIA;NP|Nepal|ASIA;ID|Indonesia|ASIA;MY|Malaysia|ASIA;SG|Singapore|ASIA;TH|Thailand|ASIA;VN|Vietnam|ASIA
PH|Philippines|ASIA;MM|Myanmar|ASIA;KH|Cambodia|ASIA;LA|Laos|ASIA;MN|Mongolia|ASIA;AF|Afghanistan|ASIA;TW|Taiwan|ASIA
HK|Hong Kong|ASIA;BT|Bhutan|ASIA;MV|Maldives|ASIA;BN|Brunei|ASIA
ZA|South Africa|AF;NG|Nigeria|AF;EG|Egypt|AF;KE|Kenya|AF;ET|Ethiopia|AF;GH|Ghana|AF;DZ|Algeria|AF;MA|Morocco|AF
TN|Tunisia|AF;LY|Libya|AF;AO|Angola|AF;TZ|Tanzania|AF;UG|Uganda|AF;CD|DR Congo|AF;CI|Ivory Coast|AF;SN|Senegal|AF
CM|Cameroon|AF;ZM|Zambia|AF;ZW|Zimbabwe|AF;MZ|Mozambique|AF;NA|Namibia|AF;BW|Botswana|AF;SD|Sudan|AF;MU|Mauritius|AF
RW|Rwanda|AF;ML|Mali|AF;BF|Burkina Faso|AF;NE|Niger|AF;TD|Chad|AF;MG|Madagascar|AF;GA|Gabon|AF;CG|Republic of the Congo|AF
GN|Guinea|AF;SO|Somalia|AF;SS|South Sudan|AF
AU|Australia|OC;NZ|New Zealand|OC;PG|Papua New Guinea|OC;FJ|Fiji|OC
"""

COUNTRIES = []  # (iso, name, region)
for _row in _RAW.replace("\n", ";").split(";"):
    if _row.strip():
        _i, _n, _r = _row.strip().split("|")
        COUNTRIES.append((_i, _n, _r))
NAME = {i: n for i, n, _ in COUNTRIES}

G20 = {"US", "CN", "JP", "DE", "GB", "FR", "IT", "CA", "KR", "IN", "BR", "RU", "AU", "MX", "ID", "SA", "TR", "AR", "ZA"}
OIL = {"SA", "RU", "IR", "IQ", "AE", "KW", "NG", "LY", "DZ", "KZ", "NO", "CA", "US", "VE", "AO", "QA", "OM"}


def L(**kw):
    return kw


# links: ISO -> (weight 0-1, why this country moves this market)
ASSETS = {
    "EURUSD": dict(name="EUR/USD", oil=False, themes=["ECB interest rate decision euro", "Federal Reserve rate decision dollar"], links={
        "US": (1.0, "Fed policy, US yields and data set the dollar side"), "DE": (0.9, "Eurozone's biggest economy: PMI, Ifo, ZEW"),
        "FR": (0.7, "Eurozone #2: budget and political risk"), "IT": (0.6, "bond spreads, eurozone stress gauge"),
        "ES": (0.5, "eurozone growth leader"), "NL": (0.4, "trade and energy hub"), "CN": (0.5, "demand for European exports"),
        "UA": (0.5, "war: energy prices and risk sentiment"), "RU": (0.5, "gas supply to Europe"), "GB": (0.4, "BoE vs ECB divergence"),
        "JP": (0.3, "carry trades / global yields"), "CH": (0.3, "safe-haven flows, SNB")}),
    "GBPUSD": dict(name="GBP/USD", oil=False, themes=["Bank of England rate decision pound", "Federal Reserve rate decision dollar"], links={
        "GB": (1.0, "BoE policy, UK CPI, jobs and gilt yields"), "US": (1.0, "Fed policy and US data set the dollar side"),
        "DE": (0.5, "main trading partner economy"), "FR": (0.4, "trading partner"), "IE": (0.4, "Brexit trade border"),
        "CN": (0.4, "global growth"), "UA": (0.3, "energy risk"), "JP": (0.3, "global yields")}),
    "USDJPY": dict(name="USD/JPY", oil=True, themes=["Bank of Japan yen intervention", "US Treasury yields Fed"], links={
        "JP": (1.0, "BoJ policy, intervention, yields"), "US": (1.0, "US yield differential drives the pair"),
        "CN": (0.6, "regional growth and risk"), "KR": (0.4, "regional peer"), "SA": (0.4, "Japan imports oil"),
        "TW": (0.4, "chip supply chain, regional risk"), "KP": (0.4, "geopolitical risk"), "RU": (0.3, "energy and risk")}),
    "XAUUSD": dict(name="Gold", oil=False, themes=["gold price central bank buying", "safe haven demand gold"], links={
        "US": (1.0, "real yields and dollar are gold's main drivers"), "CN": (0.9, "PBoC gold buying and jewelry demand"),
        "IN": (0.8, "world's top jewelry/retail demand"), "RU": (0.6, "sanctions and central-bank gold buying"),
        "TR": (0.5, "central-bank gold buying"), "PL": (0.4, "central-bank gold buying"), "IL": (0.5, "Middle East safe-haven bid"),
        "IR": (0.5, "Middle East safe-haven bid"), "UA": (0.5, "war safe-haven bid"), "AE": (0.4, "gold trading hub"),
        "CH": (0.4, "refining and trading hub"), "ZA": (0.4, "gold producer"), "AU": (0.4, "gold producer"), "JP": (0.3, "yields"),
        "SA": (0.3, "regional risk")}),
    "USOIL": dict(name="WTI Crude Oil", oil=True, themes=["OPEC+ production decision", "crude oil inventories EIA"], links={
        "SA": (1.0, "OPEC leader: output decisions"), "RU": (1.0, "OPEC+ partner, sanctions"), "US": (1.0, "largest producer, inventories, SPR"),
        "IR": (0.8, "sanctions and supply risk"), "IQ": (0.7, "OPEC producer"), "AE": (0.7, "OPEC producer"),
        "CN": (0.8, "top crude importer: demand"), "IN": (0.6, "growing importer"), "KW": (0.5, "OPEC producer"),
        "LY": (0.5, "supply disruptions"), "NG": (0.4, "OPEC producer"), "KZ": (0.4, "OPEC+ producer"), "VE": (0.4, "sanctions"),
        "NO": (0.4, "North Sea supply"), "CA": (0.4, "oil sands exports to US"), "IL": (0.4, "Middle East risk"),
        "YE": (0.4, "Red Sea shipping risk"), "JP": (0.3, "importer"), "KR": (0.3, "importer")}),
    "US30": dict(name="Dow Jones (US30)", oil=False, themes=["Wall Street earnings Dow Jones", "Federal Reserve rate outlook stocks"], links={
        "US": (1.0, "earnings, Fed, jobs, inflation, politics"), "CN": (0.6, "revenue exposure and tariffs"),
        "MX": (0.4, "trade partner/tariffs"), "CA": (0.4, "trade partner"), "JP": (0.4, "Treasury holder, yields"),
        "DE": (0.3, "global growth"), "SA": (0.3, "oil prices -> inflation"), "UA": (0.3, "war risk"), "TW": (0.3, "chips")}),
    "NAS100": dict(name="Nasdaq 100", oil=False, themes=["Nvidia Apple Microsoft earnings Nasdaq", "AI chip export controls"], links={
        "US": (1.0, "mega-cap tech earnings, Fed, regulation"), "TW": (0.8, "TSMC chip supply"), "CN": (0.7, "export controls, tariffs, demand"),
        "KR": (0.5, "memory chips"), "NL": (0.5, "ASML chip equipment"), "JP": (0.4, "yields, chip materials"),
        "IN": (0.3, "IT services/outsourcing demand"), "IL": (0.3, "tech R&D hub")}),
    "GER40": dict(name="DAX (GER40)", oil=False, themes=["DAX German economy exports", "ECB policy German industry"], links={
        "DE": (1.0, "industrial output, Ifo, exports"), "US": (0.8, "tariffs, demand, Fed"), "CN": (0.8, "largest export market for autos/machinery"),
        "FR": (0.5, "euro-area partner"), "RU": (0.5, "gas supply"), "UA": (0.5, "war"), "IT": (0.4, "euro-area partner"),
        "GB": (0.3, "trade partner")}),
    "BTCUSD": dict(name="Bitcoin", oil=False, themes=["bitcoin ETF flows", "crypto regulation SEC"], links={
        "US": (1.0, "ETF flows, SEC/regulation, liquidity"), "CN": (0.5, "mining/ban news"), "KR": (0.5, "retail trading volume"),
        "JP": (0.4, "yields, regulation"), "AE": (0.4, "crypto hub"), "SG": (0.3, "crypto hub"), "SV": (0.3, "bitcoin legal tender"),
        "RU": (0.3, "sanctions evasion/mining"), "TR": (0.3, "retail adoption"), "NG": (0.3, "retail adoption"),
        "AR": (0.3, "inflation-hedge adoption"), "KZ": (0.3, "mining")}),
    "USDINR": dict(name="USD/INR (rupee)", oil=True, themes=["RBI rupee dollar forex reserves", "FII FPI outflows India"], links={
        "IN": (1.0, "RBI policy, inflation, trade deficit, FPI flows"), "US": (1.0, "Fed, dollar index, US yields -> FPI flows"),
        "SA": (0.7, "crude supplier, remittances"), "AE": (0.7, "remittances, trade partner"), "RU": (0.6, "discounted crude imports"),
        "CN": (0.6, "largest import partner, regional risk"), "IR": (0.4, "oil route/supply risk"), "PK": (0.4, "geopolitics"),
        "JP": (0.3, "carry/yields"), "SG": (0.3, "FDI/FPI route"), "GB": (0.3, "trade deal, FDI"), "DE": (0.3, "trade partner")}),
    "NIFTY50": dict(name="Nifty 50 (India)", oil=True, themes=["Nifty Sensex FII flows", "RBI policy India economy GDP"], links={
        "IN": (1.0, "earnings, RBI, budget, monsoon, politics"), "US": (1.0, "Fed, dollar, US tech/IT demand, FII flows"),
        "CN": (0.7, "FII rotation between China and India; imports"), "SA": (0.6, "crude price -> inflation, CAD"),
        "AE": (0.5, "trade partner, remittances"), "RU": (0.5, "crude supply"), "JP": (0.4, "yen carry unwind risk"),
        "GB": (0.4, "trade deal, IT services demand"), "SG": (0.4, "FPI route"), "PK": (0.4, "border tension"),
        "TW": (0.3, "chips/electronics supply"), "DE": (0.3, "trade partner"), "ID": (0.3, "coal/palm oil imports")}),
}


def weight_for(asset, iso):
    a = ASSETS[asset]
    if iso in a["links"]:
        return a["links"][iso][0]
    w = 0.35 if iso in G20 else 0.1
    if a.get("oil") and iso in OIL:
        w = max(w, 0.3)
    return w


def channel_for(asset, iso):
    a = ASSETS[asset]
    if iso in a["links"]:
        return a["links"][iso][1]
    if a.get("oil") and iso in OIL:
        return "oil producer: crude price and supply shocks reach this market"
    return "G20 economy: global-growth/risk spillover" if iso in G20 else "minor spillover (risk sentiment, regional shocks)"


def ranked(asset, n=None):
    r = sorted(COUNTRIES, key=lambda c: (-weight_for(asset, c[0]), c[1]))
    return r if n is None else r[:n]
