"""Sector for each JSE code used on the heatmap.

Main source: ICB industries from Listcorp's JSE sector pages (sectors_icb.py).
Real Estate (an ICB supersector) is split out of Financials as "Property", so it
shows as its own group. Counters Listcorp does not list (preference shares,
recent listings, small caps) are placed by hand in EXTRA, next to their parent
company where there is one.
"""
from sectors_icb import ICB, ALIAS

REAL_ESTATE = set(
    "NRP SHC GRT HMN VKE RDF SRE FFB SRI RES HYP LTE AHB GTC EQU MSP ATT CVW SAC DIB HET "
    "EXP SSS IPF EMI SEA ACS OCT OAS SCD AHA APF TEX NRL PPR DLT".split())

EXTRA = {
    # preference shares and other lines of listed companies
    "SBPP": "Financials", "NVETNQ": "Financials", "DSBP": "Financials", "INPP": "Financials",
    "CPIP": "Financials", "NTCP": "Health Care", "GNDP": "Industrials",
    # not on Listcorp, placed by type
    "CPR": "Basic Materials", "MTU": "Basic Materials", "MKR": "Oil & Gas",
    "BAC": "Financials", "MHB": "Financials",
    "FTB": "Property", "FTA": "Property", "BTN": "Property", "PHP": "Property", "CPP": "Property",
    "SSU": "Consumer Services", "GRSP": "Consumer Services", "SZK": "Consumer Goods",
    "CCD": "Telecommunications", "XII": "Technology", "CCC": "Health Care",
    "NTU": "Industrials", "FTH": "Industrials",
}

SECTOR = {}
for industry, codes in ICB.items():
    for c in codes.split():
        c = ALIAS.get(c, c)
        SECTOR[c] = "Property" if c in REAL_ESTATE else industry
SECTOR.update(EXTRA)
