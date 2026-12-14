"""ETF category for each JSE ETF code, from the JSE ETF list (ETF_List_v.101_0.xlsx,
 sheet "ETF Web data", John's upload of 11 Dec 2026). Exchange traded notes (ETNs)
 are not in that list and are placed by type in etf_category() below."""
ETF_CAT = {
    **dict.fromkeys('ETFT40 ETFSWX FNBT40 STX40 SYGT40'.split(), 'Top 40'),
    **dict.fromkeys('CTOP50 FNBMID ORBT30 STXVEQ STXLVL STXSHA STXCAP STXDIV STXFIN STXIND STXJGE STXMMT STXQUA STXRAF STXRES WNXT40 WTOP20'.split(), 'Local equity'),
    **dict.fromkeys('CSP500 ETF500 ETF5IT ETFEMA ETFSRI ETFWLD FNB500 FNBEMG FNBEQF FNBWDM GLOBAL GLODIV STX500 STXACW STXCHN STXEME STXEMG STXEUR STXESG STXIFR STXJPN STXNDA STXNDQ STXWDM STXWIS SYG500 SYGCN SYGEMF SYGESG SYGEU SYGJP SYGUK SYGUS SYGWD'.split(), 'International equity'),
    **dict.fromkeys('ETFGLD ETFPLD ETFPLT ETFRHO GLD NGPLD NGPLT'.split(), 'Commodities'),
    **dict.fromkeys('CSGOVI CSYSB ETFBND FNBINF STXGVI STXGOV STXILB'.split(), 'Local bonds'),
    **dict.fromkeys('DCCUSD DCCUS2 ETFGGB ETFUSD FNBWGB STXNAM STXGBD'.split(), 'International bonds'),
    **dict.fromkeys('STXGLB'.split(), 'Multi-asset'),
    **dict.fromkeys('CSPROP ETFSAP STXPRO'.split(), 'Local property'),
    **dict.fromkeys('ETFGRE GLPROP RWGPR RWINC STXGLP SYGP'.split(), 'International property'),
    **dict.fromkeys('27FGMF 27FGSE 27FLCE 27FSMF 91DINC 91GEQ 91GINC 91SAEQ AAGEET AASAET ADXWWE AGOGB AFXBAL AFXFLX AFXGLP AGOGE AMPSTI APACXJ AQUA ASIETF AWWHC BEST BGFMAI CARTBL COGCAP COGEM COGES COGMAN COGOE COOPTI COUSDI EASY3 EASY5 EASY7 EASYAI EASYBF EASYGE ETFSAB INCOME IVYAI LAUFFE MITONC ORBIGG OYSTER PANDA PBLNCD PCWGE PIPETF PMXINC PREGIP PWMEXI RFFI RWAGP SQRL STXINC STXSAI SYFANG SYG4IR SYGH TBIGTF TBIMAI VUNGLE WGINC'.split(), 'Actively managed'),
}
# Not in the JSE list; placed by type
ETF_CAT.update({"UMMIEA": "International equity", "STXTRA": "Local bonds"})

# Lines EODHD lists as ETFs that are really ordinary shares
NOT_ETF = {"YYLBEE"}


def etf_category(code, name=""):
    if code in ETF_CAT:
        return ETF_CAT[code]
    if code.startswith("NEW") and "Currency" in (name or ""):
        return "Currency ETNs"
    if code == "NEWPLT":
        return "Commodities"
    if "ETN" in code:
        return "ETNs on US shares"
    return "Other ETFs"
