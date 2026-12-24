#!/usr/bin/env python3
"""
Positioning pull for the healthcare services return drivers study. Version 1.

Public sources, no keys:
  1. Insider trades: the SEC's quarterly Insider Transactions Data Sets (Forms 3, 4 and 5), from 2015.
     Kept: open-market purchases and sales (transaction codes P and S) in the names in the universe.
  2. Short interest: FINRA's twice-monthly short interest files, from 2018, and FINRA's query service
     for consolidated short interest. Both are tried because it is not clear ahead of time which one
     carries exchange-listed names for which dates.
  3. Daily short sale volume: FINRA's consolidated daily file, from August 2018.

Outputs (folder "output"):
  insider_trades.csv              one row per open-market purchase or sale
  insider_status.csv              one row per quarterly SEC file
  finra_short_interest_files.csv  rows for our names from the twice-monthly files
  finra_short_interest_api.csv    rows for our names from the FINRA query service, if it answers
  short_volume_daily.csv          daily short volume and total volume for our names
  run_log.txt
"""
import csv, io, json, os, sys, time, zipfile, datetime, urllib.request, urllib.error

OUT = "out_insiders"
T0 = time.time()
INSIDER_FROM = 2015
SHORT_FILES_FROM = datetime.date(2018, 1, 1)
SHORT_VOLUME_FROM = datetime.date(2018, 8, 1)
SHORT_VOLUME_BUDGET = 35 * 60
# The SEC asks automated tools to identify themselves with a contact address. Change this line to use a different one.
SEC_CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"
# Batch 5: the services names that were in the Russell 3000 and are not in the study, keyed by SEC company number from Bloomberg.
EXTRA = [('AET UN', 'Managed Health Care'), ('LBMH UA', 'Drug Retail'), ('MDVLQ UR', 'Drug Retail'), ('RADCQ UN', 'Drug Retail'), ('WBA UW', 'Drug Retail'), ('ACCHD UN', 'Health Care Distributors'), ('ACETQ UW', 'Health Care Distributors'), ('CVET UW', 'Health Care Distributors'), ('MWIV UW', 'Health Care Distributors'), ('PDCO UW', 'Health Care Distributors'), ('PETQ UW', 'Health Care Distributors'), ('PMC UN', 'Health Care Distributors'), ('ABAX UW', 'Health Care Equipment'), ('HSKA UR', 'Health Care Equipment'), ('1850925D UW', 'Health Care Facilities'), ('AACH UN', 'Health Care Facilities'), ('ALR UN', 'Health Care Facilities'), ('ALR UR', 'Health Care Facilities'), ('CANOQ UN', 'Health Care Facilities'), ('GENNQ UN', 'Health Care Facilities'), ('HNGR UN', 'Health Care Facilities'), ('KND UN', 'Health Care Facilities'), ('LPNT UW', 'Health Care Facilities'), ('QHCCQ UN', 'Health Care Facilities'), ('SCAI UW', 'Health Care Facilities'), ('SEM UN', 'Health Care Facilities'), ('1922758D UN', 'Health Care REITs'), ('2291909D UN', 'Health Care REITs'), ('2392595D UN', 'Health Care REITs'), ('CCP UN', 'Health Care REITs'), ('CHCT UN', 'Health Care REITs'), ('DHC UN', 'Health Care REITs'), ('DHC UW', 'Health Care REITs'), ('HCT UW', 'Health Care REITs'), ('LTC UN', 'Health Care REITs'), ('QCP UN', 'Health Care REITs'), ('SILA UN', 'Health Care REITs'), ('SNR UN', 'Health Care REITs'), ('STRW UA', 'Health Care REITs'), ('UHT UN', 'Health Care REITs'), ('XRN UN', 'Health Care REITs'), ('1469138D UN', 'Health Care Services'), ('1618448D UQ', 'Health Care Services'), ('1816133D UW', 'Health Care Services'), ('1917130D UW', 'Health Care Services'), ('1933924D UN', 'Health Care Services'), ('2556796D UN', 'Health Care Services'), ('2655957D UW', 'Health Care Services'), ('9980328D UN', 'Health Care Services'), ('9990827D UR', 'Health Care Services'), ('9990827D UW', 'Health Care Services'), ('ACCD UW', 'Health Care Services'), ('ADPTQ UN', 'Health Care Services'), ('AFAM UW', 'Health Care Services'), ('AGTI UN', 'Health Care Services'), ('AIRM UW', 'Health Care Services'), ('AIRS UQ', 'Health Care Services'), ('AMED UW', 'Health Care Services'), ('AMSG UW', 'Health Care Services'), ('APR UW', 'Health Care Services'), ('ARA UN', 'Health Care Services'), ('ATIP UN', 'Health Care Services'), ('BDSX UQ', 'Health Care Services'), ('CCRN UW', 'Health Care Services'), ('CMAXQ UW', 'Health Care Services'), ('CNTGF UQ', 'Health Care Services'), ('CSTL UQ', 'Health Care Services'), ('CTRX UW', 'Health Care Services'), ('DPLO UN', 'Health Care Services'), ('EHAB UN', 'Health Care Services'), ('ESRX UW', 'Health Care Services'), ('EVHC UN', 'Health Care Services'), ('EXAM UN', 'Health Care Services'), ('FLGT UQ', 'Health Care Services'), ('GH UW', 'Health Care Services'), ('GTIV UW', 'Health Care Services'), ('INFU UA', 'Health Care Services'), ('IPCM UW', 'Health Care Services'), ('LDR UN', 'Health Care Services'), ('LHCG UW', 'Health Care Services'), ('MEHCQ UW', 'Health Care Services'), ('MODVQ UW', 'Health Care Services'), ('NNOX UQ', 'Health Care Services'), ('NRC UW', 'Health Care Services'), ('NRTSF UA', 'Health Care Services'), ('NVTAQ UN', 'Health Care Services'), ('OCR UN', 'Health Care Services'), ('OMDA UW', 'Health Care Services'), ('ONEM UW', 'Health Care Services'), ('OPK UN', 'Health Care Services'), ('OPK UW', 'Health Care Services'), ('OSH UN', 'Health Care Services'), ('OTRKQ UQ', 'Health Care Services'), ('OTRKQ UR', 'Health Care Services'), ('PHLT UW', 'Health Care Services'), ('PIII UR', 'Health Care Services'), ('QIPT UR', 'Health Care Services'), ('RCM UW', 'Health Care Services'), ('SBC UQ', 'Health Care Services'), ('SGFY UN', 'Health Care Services'), ('SMED UR', 'Health Care Services'), ('SRTA UR', 'Health Care Services'), ('TALK UR', 'Health Care Services'), ('TLMD UW', 'Health Care Services'), ('TVTY UW', 'Health Care Services'), ('VMD UR', 'Health Care Services'), ('WGS UW', 'Health Care Services'), ('SIRO UW', 'Health Care Supplies'), ('1477687D UW', 'Health Care Technology'), ('1885807D UW', 'Health Care Technology'), ('2318624D UW', 'Health Care Technology'), ('BBLNF UN', 'Health Care Technology'), ('CERN UW', 'Health Care Technology'), ('CHNG UW', 'Health Care Technology'), ('CNVY UN', 'Health Care Technology'), ('CNXR UQ', 'Health Care Technology'), ('COTV UN', 'Health Care Technology'), ('CSLT UN', 'Health Care Technology'), ('DRIO UR', 'Health Care Technology'), ('FORA UR', 'Health Care Technology'), ('HMSY UW', 'Health Care Technology'), ('HTFL UW', 'Health Care Technology'), ('ICAD UR', 'Health Care Technology'), ('IMPR UN', 'Health Care Technology'), ('IMS UN', 'Health Care Technology'), ('LVGO UW', 'Health Care Technology'), ('MDAS UW', 'Health Care Technology'), ('MDSO UW', 'Health Care Technology'), ('NHIQ UW', 'Health Care Technology'), ('NXGN UW', 'Health Care Technology'), ('PEARQ UR', 'Health Care Technology'), ('PGND UN', 'Health Care Technology'), ('SDGR UW', 'Health Care Technology'), ('SHCR UW', 'Health Care Technology'), ('SLP UR', 'Health Care Technology'), ('SLP UW', 'Health Care Technology'), ('TBRG UW', 'Health Care Technology'), ('TRHC UQ', 'Health Care Technology'), ('VCRA UN', 'Health Care Technology'), ('2505298D UW', 'Life Sciences Tools & Services'), ('2599359D UW', 'Life Sciences Tools & Services'), ('AFFX UW', 'Life Sciences Tools & Services'), ('AKYA UW', 'Life Sciences Tools & Services'), ('AMRI UW', 'Life Sciences Tools & Services'), ('BLFS UR', 'Life Sciences Tools & Services'), ('CBM UN', 'Life Sciences Tools & Services'), ('CDT UQ', 'Life Sciences Tools & Services'), ('CELL UW', 'Life Sciences Tools & Services'), ('CIRC UQ', 'Life Sciences Tools & Services'), ('CVD UN', 'Life Sciences Tools & Services'), ('DNA UN', 'Life Sciences Tools & Services'), ('ENZB UN', 'Life Sciences Tools & Services'), ('ISO UW', 'Life Sciences Tools & Services'), ('MXCT UW', 'Life Sciences Tools & Services'), ('NOTVQ UR', 'Life Sciences Tools & Services'), ('NSTGQ UQ', 'Life Sciences Tools & Services'), ('OABI UQ', 'Life Sciences Tools & Services'), ('OMIC UW', 'Life Sciences Tools & Services'), ('PPD UW', 'Life Sciences Tools & Services'), ('PRAH UW', 'Life Sciences Tools & Services'), ('PRXL UW', 'Life Sciences Tools & Services'), ('PSNL UQ', 'Life Sciences Tools & Services'), ('PTHN UN', 'Life Sciences Tools & Services'), ('QGEN UN', 'Life Sciences Tools & Services'), ('QGEN UW', 'Life Sciences Tools & Services'), ('QGENN S2', 'Life Sciences Tools & Services'), ('QSI UQ', 'Life Sciences Tools & Services'), ('QTRX UQ', 'Life Sciences Tools & Services'), ('RPID UW', 'Life Sciences Tools & Services'), ('SHC UW', 'Life Sciences Tools & Services'), ('SLGC UQ', 'Life Sciences Tools & Services'), ('SNCE UQ', 'Life Sciences Tools & Services'), ('SQNM UW', 'Life Sciences Tools & Services'), ('TBIO UW', 'Life Sciences Tools & Services'), ('TECH UW', 'Life Sciences Tools & Services'), ('TEM UW', 'Life Sciences Tools & Services'), ('TRLN UW', 'Life Sciences Tools & Services'), ('VWR UW', 'Life Sciences Tools & Services'), ('GTS UN', 'Managed Health Care'), ('HNT UN', 'Managed Health Care'), ('MGLN UW', 'Managed Health Care'), ('NEUE UN', 'Managed Health Care'), ('UAM UN', 'Managed Health Care'), ('WCG UN', 'Managed Health Care'), ('CTLT UN', 'Pharmaceuticals')]
EXTRA_CIK = {'AET UN': 1122304, 'LBMH UA': 17485, 'MDVLQ UR': 1402479, 'RADCQ UN': 84129, 'WBA UW': 1618921, 'ACCHD UN': 75252, 'ACETQ UW': 2034, 'CVET UW': 1752836, 'MWIV UW': 1323974, 'PDCO UW': 891024, 'PETQ UW': 1668673, 'PMC UN': 1388195, 'ABAX UW': 881890, 'HSKA UR': 1038133, '1850925D UW': 817366, 'AACH UN': 1606180, 'ALR UN': 1159281, 'ALR UR': 1159281, 'CANOQ UN': 1800682, 'GENNQ UN': 1351051, 'HNGR UN': 722723, 'KND UN': 1060009, 'LPNT UW': 1301611, 'QHCCQ UN': 1650445, 'SCAI UW': 1411574, 'SEM UN': 1320414, '1922758D UN': 1499686, '2291909D UN': 1616314, '2392595D UN': 1574540, 'CCP UN': 1639947, 'CHCT UN': 1631569, 'DHC UN': 1075415, 'DHC UW': 1075415, 'HCT UW': 1499875, 'LTC UN': 887905, 'QCP UN': 1677203, 'SILA UN': 1567925, 'SNR UN': 1610114, 'STRW UA': 1782430, 'UHT UN': 798783, 'XRN UN': 1533615, '1469138D UN': 1578318, '1618448D UQ': 817135, '1816133D UW': 792641, '1917130D UW': 1574774, '1933924D UN': 1608638, '2556796D UN': 1082754, '2655957D UW': 1577916, '9980328D UN': 2022473, '9990827D UR': 1472595, '9990827D UW': 1472595, 'ACCD UW': 1481646, 'ADPTQ UN': 1602367, 'AFAM UW': 799231, 'AGTI UN': 1749704, 'AIRM UW': 816159, 'AIRS UQ': 1870940, 'AMED UW': 896262, 'AMSG UW': 895930, 'APR UW': 1735803, 'ARA UN': 1498068, 'ATIP UN': 1815849, 'BDSX UQ': 1439725, 'CCRN UW': 1141103, 'CMAXQ UW': 1813914, 'CNTGF UQ': 1757097, 'CSTL UQ': 1447362, 'CTRX UW': 1363851, 'DPLO UN': 1610092, 'EHAB UN': 1803737, 'ESRX UW': 1532063, 'EVHC UN': 1678531, 'EXAM UN': 1498021, 'FLGT UQ': 1674930, 'GH UW': 1576280, 'GTIV UW': 1096142, 'INFU UA': 1337013, 'IPCM UW': 1410471, 'LDR UN': 825410, 'LHCG UW': 1303313, 'MEHCQ UW': 1804591, 'MODVQ UW': 1220754, 'NNOX UQ': 1795251, 'NRC UW': 70487, 'NRTSF UA': 1409916, 'NVTAQ UN': 1501134, 'OCR UN': 353230, 'OMDA UW': 1611115, 'ONEM UW': 1404123, 'OPK UN': 944809, 'OPK UW': 944809, 'OSH UN': 1564406, 'OTRKQ UQ': 1136174, 'OTRKQ UR': 1136174, 'PHLT UW': 1550695, 'PIII UR': 1832511, 'QIPT UR': 1540013, 'RCM UW': 1910851, 'SBC UQ': 1930313, 'SGFY UN': 1828182, 'SMED UR': 898770, 'SRTA UR': 1779128, 'TALK UR': 1803901, 'TLMD UW': 1791091, 'TVTY UW': 704415, 'VMD UR': 1729149, 'WGS UW': 1818331, 'SIRO UW': 1014507, '1477687D UW': 944765, '1885807D UW': 1131096, '2318624D UW': 1619954, 'BBLNF UN': 1866390, 'CERN UW': 804753, 'CHNG UW': 1756497, 'CNVY UN': 1787640, 'CNXR UQ': 1211759, 'COTV UN': 1657197, 'CSLT UN': 1433714, 'DRIO UR': 1533998, 'FORA UR': 1829280, 'HMSY UW': 1196501, 'HTFL UW': 1464521, 'ICAD UR': 749660, 'IMPR UN': 1328015, 'IMS UN': 1595262, 'LVGO UW': 1639225, 'MDAS UW': 1254419, 'MDSO UW': 1453814, 'NHIQ UW': 1566469, 'NXGN UW': 708818, 'PEARQ UR': 1835567, 'PGND UN': 1633142, 'SDGR UW': 1490978, 'SHCR UW': 1816233, 'SLP UR': 1023459, 'SLP UW': 1023459, 'TBRG UW': 1169445, 'TRHC UQ': 1651561, 'VCRA UN': 1129260, '2505298D UW': 1610950, '2599359D UW': 1033905, 'AFFX UW': 913077, 'AKYA UW': 1711933, 'AMRI UW': 1065087, 'BLFS UR': 834365, 'CBM UN': 820081, 'CDT UQ': 1896212, 'CELL UW': 1689657, 'CIRC UQ': 1605888, 'CVD UN': 1023131, 'DNA UN': 1830214, 'ENZB UN': 316253, 'ISO UW': 1615055, 'MXCT UW': 1287098, 'NOTVQ UR': 720154, 'NSTGQ UQ': 1401708, 'OABI UQ': 1846253, 'OMIC UW': 1850906, 'PPD UW': 1793294, 'PRAH UW': 1613859, 'PRXL UW': 799729, 'PSNL UQ': 1527753, 'PTHN UN': 1643848, 'QGEN UN': 1015820, 'QGEN UW': 1015820, 'QGENN S2': 1015820, 'QSI UQ': 1816431, 'QTRX UQ': 1503274, 'RPID UW': 1380106, 'SHC UW': 1822479, 'SLGC UQ': 1837412, 'SNCE UQ': 1819113, 'SQNM UW': 1076481, 'TBIO UW': 1850079, 'TECH UW': 842023, 'TEM UW': 1717115, 'TRLN UW': 1162194, 'VWR UW': 1412232, 'GTS UN': 1171662, 'HNT UN': 916085, 'MGLN UW': 19411, 'NEUE UN': 1671284, 'UAM UN': 1514128, 'WCG UN': 1279363, 'CTLT UN': 1596783}

UAS = [{"User-Agent": "external-factors-research-pull/1.0"}, {}, {"User-Agent": "curl/8.5.0"}]

UNIVERSE = [
    # label as in the worksheet, group
    ('CYH', 'HOSPITALS'),
    ('UHS', 'HOSPITALS'),
    ('THC', 'HOSPITALS'),
    ('ARDT US', 'HOSPITALS'),
    ('NUTX US', 'HOSPITALS'),
    ('HCA', 'HOSPITALS'),
    ('MOH US', 'LEGACY PAYOR'),
    ('HUM', 'LEGACY PAYOR'),
    ('UNH', 'LEGACY PAYOR'),
    ('ELV US', 'LEGACY PAYOR'),
    ('CNC', 'LEGACY PAYOR'),
    ('CI', 'LEGACY PAYOR'),
    ('CLOV US', 'EMERGING PAYOR'),
    ('ALHC US', 'EMERGING PAYOR'),
    ('OSCR US', 'EMERGING PAYOR'),
    ('INNV US', 'EMERGING RISK PROVIDER'),
    ('PRVA US', 'EMERGING RISK PROVIDER'),
    ('EVH US', 'EMERGING RISK PROVIDER'),
    ('AGL US', 'EMERGING RISK PROVIDER'),
    ('STLN US', 'EMERGING RISK PROVIDER'),
    ('ASTH US', 'EMERGING RISK PROVIDER'),
    ('WBA', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('OPCH US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('BTSG US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('PGNY US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CVS', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('GRDN US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CYRX US', 'DISTRIBUTORS'),
    ('OMI', 'DISTRIBUTORS'),
    ('MDLN US', 'DISTRIBUTORS'),
    ('CAH', 'DISTRIBUTORS'),
    ('AHCO US', 'DISTRIBUTORS'),
    ('MCK', 'DISTRIBUTORS'),
    ('COR US', 'DISTRIBUTORS'),
    ('LFST US', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MODV US', 'HEALTH/BEHAVIORAL SERVICES'),
    ('ACHC', 'HEALTH/BEHAVIORAL SERVICES'),
    ('CRVL', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MMS', 'HEALTH/BEHAVIORAL SERVICES'),
    ('FMS', 'DIALYSIS'),
    ('DVA', 'DIALYSIS'),
    ('DCGO US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('JYNT US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('SGRY', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('USPH', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('CON US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('RDNT US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('LMRI US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AMN', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('MD', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AVAH US', 'POST ACUTE'),
    ('PACS US', 'POST ACUTE'),
    ('SEM', 'POST ACUTE'),
    ('HCSG', 'POST ACUTE'),
    ('PNTG US', 'POST ACUTE'),
    ('NHC', 'POST ACUTE'),
    ('ENSG', 'POST ACUTE'),
    ('EHC', 'POST ACUTE'),
    ('AMED', 'HOME HEALTH'),
    ('EHAB US', 'HOME HEALTH'),
    ('CHE', 'HOME HEALTH'),
    ('ADUS', 'HOME HEALTH'),
    ('LFMD US', 'HCIT'),
    ('CLVT US', 'HCIT'),
    ('MDRX', 'HCIT'),
    ('AMWL US', 'HCIT'),
    ('DH US', 'HCIT'),
    ('TDOC US', 'HCIT'),
    ('HNGE US', 'HCIT'),
    ('OMCL', 'HCIT'),
    ('VEEV US', 'HCIT'),
    ('DOCS US', 'HCIT'),
    ('PINC', 'HCIT'),
    ('OMDA US', 'HCIT'),
    ('PHR US', 'HCIT'),
    ('HQY', 'HCIT'),
    ('OPRX US', 'HCIT'),
    ('WAY US', 'HCIT'),
    ('HSTM', 'HCIT'),
    ('CCSI US', 'HCIT'),
    ('HIMS US', 'HCIT'),
    ('GDRX US', 'HCIT'),
    ('HCAT US', 'HCIT'),
    ('CTEV US', 'HCIT'),
    ('ODD US', 'HCIT'),
    ('CERT US', 'CROs/PHARMA SERVICES'),
    ('ICLR', 'CROs/PHARMA SERVICES'),
    ('CRL', 'CROs/PHARMA SERVICES'),
    ('IQV US', 'CROs/PHARMA SERVICES'),
    ('FTRE US', 'CROs/PHARMA SERVICES'),
    ('MEDP', 'CROs/PHARMA SERVICES'),
    ('IPA US', 'CROs/PHARMA SERVICES'),
    ('NOTV US', 'CROs/PHARMA SERVICES'),
    ('SLP US', 'CROs/PHARMA SERVICES'),
    ('ABCL US', 'CROs/PHARMA SERVICES'),
    ('CSBR', 'CMOs/PHARMA SERVICES'),
    ('WST US', 'CMOs/PHARMA SERVICES'),
    ('CDMO', 'CMOs/PHARMA SERVICES'),
    ('CTLT', 'CMOs/PHARMA SERVICES'),
    ('STSS US', 'CMOs/PHARMA SERVICES'),
    ('LFCR US', 'CMOs/PHARMA SERVICES'),
    ('STVN US', 'CMOs/PHARMA SERVICES'),
    ('ATR US', 'CMOs/PHARMA SERVICES'),
    ('NEO', 'DIAGNOSTIC SERVICES'),
    ('DGX', 'DIAGNOSTIC SERVICES'),
    ('LH', 'DIAGNOSTIC SERVICES'),
    ('PDCO US', 'DENTAL'),
    ('ZIMV US', 'DENTAL'),
    ('ALGN US', 'DENTAL'),
    ('NVST US', 'DENTAL'),
    ('XRAY US', 'DENTAL'),
    ('HSIC US', 'DENTAL'),
    ('PAHC', 'VET'),
    ('IDXX', 'VET'),
    ('PETQ', 'VET'),
    ('CHWY US', 'VET'),
    ('ELAN', 'VET'),
    ('TRUP', 'VET'),
    ('PETS', 'VET'),
    ('ZTS', 'VET'),
    ('WOOF US', 'VET'),
    ('EHTH', 'PRIVATE EXCHANGES'),
    ('GOCO US', 'PRIVATE EXCHANGES'),
    ('AON', 'PRIVATE EXCHANGES'),
    ('SLQT US', 'PRIVATE EXCHANGES'),
    ('SRCL', 'OTHER HC SERVICES'),
    ('WCN', 'OTHER HC SERVICES'),
    ('SCI', 'OTHER HC SERVICES'),
    ('CRLBF US', 'CANNABIS'),
    ('JUSHF US', 'CANNABIS'),
    ('LFLY US', 'CANNABIS'),
    ('CRON', 'CANNABIS'),
    ('GRWG US', 'CANNABIS'),
    ('CGC US', 'CANNABIS'),
    ('TLRY US', 'CANNABIS'),
    ('HYFM US', 'CANNABIS'),
    ('GNLN US', 'CANNABIS'),
    ('OGI US', 'MEDICAL CANNABIS'),
    ('MPT US', 'HEALTHCARE REITs'),
    ('ARE', 'HEALTHCARE REITs'),
    ('OHI', 'HEALTHCARE REITs'),
    ('HR US', 'HEALTHCARE REITs'),
    ('AHR US', 'HEALTHCARE REITs'),
    ('WELL', 'HEALTHCARE REITs'),
    ('SNDA US', 'HEALTHCARE REITs'),
    ('NHI US', 'HEALTHCARE REITs'),
    ('JAN US', 'HEALTHCARE REITs'),
    ('SBRA', 'HEALTHCARE REITs'),
    ('DOC', 'HEALTHCARE REITs'),
    ('CTRE', 'HEALTHCARE REITs'),
    ('VTR', 'HEALTHCARE REITs'),
    ('BKD', 'HEALTHCARE REITs'),
    ('ILMN US', 'LST Trunz #2'),
    ('TXG US', 'LST Trunz #2'),
    ('SEER US', 'LST Trunz #2'),
    ('TKNO US', 'LST Trunz #2'),
    ('MRVI US', 'LST Trunz #2'),
    ('ENTG US', 'LST Trunz #2'),
    ('ADPT US', 'LST Trunz #2'),
    ('BRKR', 'LST Trunz #2'),
    ('GRAL US', 'LST Trunz #2'),
    ('AZTA US', 'LST Trunz #2'),
    ('CTKB US', 'LST Trunz #2'),
    ('MASS US', 'LST Trunz #2'),
    ('A', 'LST Trunz #2'),
    ('RVTY US', 'LST Trunz #2'),
    ('RGEN', 'LST Trunz #2'),
    ('NAUT US', 'LST Trunz #2'),
    ('WAT US', 'LST Trunz #2'),
    ('PACB US', 'LST Trunz #2'),
    ('MLAB', 'LST Trunz #2'),
    ('AVTR US', 'LST Trunz #2'),
    ('BLFS US', 'LST Trunz #2'),
    ('OMIC US', 'LST Trunz #2'),
    ('RPID US', 'LST Trunz #2'),
    ('SCND US', 'LST Trunz #2'),
    ('TECH US', 'LST Trunz #2'),
    ('DYAI US', 'LST Trunz #2'),
    ('MDT', 'LST Trunz #2'),
    ('BAX', 'LST Trunz #2'),
    ('BNGO US', 'LST Trunz #2'),
    ('CDXS US', 'LST Trunz #2'),
    ('HBIO', 'LST Trunz #2'),
    ('DHR', 'LST Trunz #2'),
    ('TMO', 'LST Trunz #2'),
    ('ABT', 'LST Trunz #2'),
    ('BIO', 'LST Trunz #2'),
    ('JNJ', 'LST Trunz #2'),
    ('BDX', 'LST Trunz #2'),
    ('MTD', 'LST Trunz #2'),
    ('ABSI US', 'LST Trunz #2'),
    ('CAI US', 'LST Trunz #2'),
    ('DXCM US', 'LST Trunz #2'),
]


def log(msg):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    try:
        with open(os.path.join(OUT, "run_log.txt"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def write_dicts(name, rows, first_cols=()):
    cols = list(first_cols)
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])
    return len(rows)


def get(url, header_sets, timeout=60, data=None, extra=None):
    """Returns (bytes, None) or (None, reason). A 404 is reported straight away without retrying."""
    last = None
    for h in header_sets:
        try:
            hd = dict(h); hd.update(extra or {})
            req = urllib.request.Request(url, data=data, headers=hd)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), None
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code in (404, 400):
                return None, last
            time.sleep(2)
        except Exception as e:
            last = str(e)[:100]; time.sleep(2)
    return None, last


def us_symbol(label):
    return label.split()[0].replace("/", "-").upper()


SYMS = {us_symbol(l): l for l, g in UNIVERSE}


# ----------------------------------------------------------------------------- 1. insider trades
def member(z, suffix):
    for n in z.namelist():
        if n.upper().endswith(suffix):
            return n
    return None


def tsv(z, name):
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace"), delimiter="\t")


def pull_insiders():
    raw, why = get("https://www.sec.gov/files/company_tickers.json", [{"User-Agent": SEC_CONTACT}])
    if raw is None:
        log("Insider trades: SEC ticker list FAILED (%s). Skipped." % why); return
    cik_label = {}
    for v in json.loads(raw.decode("utf-8")).values():
        s = str(v.get("ticker", "")).upper()
        if s in SYMS:
            cik_label[int(v.get("cik_str"))] = SYMS[s]
    log("Insider trades: %d of our names matched to SEC company numbers" % len(cik_label))
    cik_label = {}
    for lab, c in EXTRA_CIK.items(): cik_label.setdefault(int(c), lab)
    log("Insider trades: using %d SEC company numbers for the names not in the study" % len(cik_label))
    today = datetime.date.today(); rows, status, misses = [], [], 0
    for y in range(INSIDER_FROM, today.year + 1):
        for q in (1, 2, 3, 4):
            if (y, q) > (today.year, (today.month - 1) // 3 + 1):
                continue
            tag = "%dq%d" % (y, q); raw = None
            for host in ("www.sec.gov", "dcm.sec.gov"):
                raw, why = get("https://%s/files/structureddata/data/insider-transactions-data-sets/%s_form345.zip" % (host, tag), [{"User-Agent": SEC_CONTACT}], timeout=180)
                time.sleep(0.5)
                if raw is not None:
                    break
            if raw is None:
                status.append({"quarter_file": tag, "result": "NOT AVAILABLE: %s" % why, "trades_kept": 0}); misses += 1
                continue
            try:
                z = zipfile.ZipFile(io.BytesIO(raw))
                sub, own, trn = member(z, "SUBMISSION.TSV"), member(z, "REPORTINGOWNER.TSV"), member(z, "NONDERIV_TRANS.TSV")
                keep = {}
                for r in tsv(z, sub):
                    try:
                        cik = int(r.get("ISSUERCIK") or 0)
                    except ValueError:
                        continue
                    if cik in cik_label:
                        keep[r.get("ACCESSION_NUMBER")] = {"label": cik_label[cik], "issuer_symbol": r.get("ISSUERTRADINGSYMBOL", ""), "issuer_cik": cik, "filing_date": r.get("FILING_DATE", ""),
                                                           "document_type": r.get("DOCUMENT_TYPE", ""), "plan_10b5_1": r.get("AFF10B5ONE", "")}
                owner = {}
                for r in tsv(z, own):
                    a = r.get("ACCESSION_NUMBER")
                    if a in keep and a not in owner:
                        owner[a] = {"owner_name": r.get("RPTOWNERNAME", ""), "owner_relationship": r.get("RPTOWNER_RELATIONSHIP", ""), "owner_title": r.get("RPTOWNER_TITLE", "")}
                n = 0
                for r in tsv(z, trn):
                    a = r.get("ACCESSION_NUMBER")
                    if a in keep and (r.get("TRANS_CODE") or "").strip().upper() in ("P", "S"):
                        row = dict(keep[a]); row.update(owner.get(a, {}))
                        row.update({"trans_date": r.get("TRANS_DATE", ""), "trans_code": r.get("TRANS_CODE", ""), "shares": r.get("TRANS_SHARES", ""), "price": r.get("TRANS_PRICEPERSHARE", ""),
                                    "acquired_or_disposed": r.get("TRANS_ACQUIRED_DISP_CD", ""), "shares_owned_after": r.get("SHRS_OWND_FOLWNG_TRANS", ""),
                                    "direct_or_indirect": r.get("DIRECT_INDIRECT_OWNERSHIP", ""), "security_title": r.get("SECURITY_TITLE", ""), "accession": a, "quarter_file": tag})
                        rows.append(row); n += 1
                status.append({"quarter_file": tag, "result": "ok", "filings_in_our_names": len(keep), "trades_kept": n})
                log("Insider trades %s: %d filings in our names, %d purchases and sales kept" % (tag, len(keep), n))
            except Exception as e:
                status.append({"quarter_file": tag, "result": "FAILED: %s" % str(e)[:100], "trades_kept": 0})
                log("Insider trades %s FAILED: %s" % (tag, str(e)[:100]))
            write_dicts("insider_trades.csv", rows, ("label", "issuer_symbol", "filing_date", "trans_date", "trans_code", "shares", "price", "owner_name", "owner_relationship", "owner_title"))
            write_dicts("insider_status.csv", status, ("quarter_file", "result", "filings_in_our_names", "trades_kept"))
    log("Insider trades total: %d purchases and sales, %d quarterly files not available" % (len(rows), misses))


# ----------------------------------------------------------------------------- 2. short interest
def settlement_candidates():
    d = SHORT_FILES_FROM; out = []
    while d <= datetime.date.today():
        mid = datetime.date(d.year, d.month, 15)
        nxt = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        end = nxt - datetime.timedelta(days=1)
        out += [mid, end]; d = nxt
    return [x for x in out if x <= datetime.date.today()]


def parse_delimited(text):
    lines = text.splitlines()
    if not lines:
        return [], []
    delim = "|" if lines[0].count("|") > lines[0].count(",") else ","
    rdr = csv.reader(lines, delimiter=delim)
    header = [h.strip() for h in next(rdr)]
    return header, rdr


def pull_short_interest_files():
    rows, got, fails = [], 0, 0
    for target in settlement_candidates():
        text = None
        for back in range(0, 5):                                  # settlement falls on the business day on or before the 15th and month end
            d = target - datetime.timedelta(days=back)
            if d.weekday() >= 5:
                continue
            raw, why = get("https://cdn.finra.org/equity/otcmarket/biweekly/shrt%s.csv" % d.strftime("%Y%m%d"), UAS, timeout=90)
            if raw is not None:
                text = raw.decode("utf-8", errors="replace"); break
        if text is None:
            fails += 1
            if got == 0 and fails >= 8:
                log("Short interest files: the first eight dates all failed (%s). Skipped." % why); break
            continue
        header, rdr = parse_delimited(text)
        si = next((i for i, h in enumerate(header) if "symbol" in h.lower()), None)
        if si is None:
            fails += 1; continue
        n = 0
        for r in rdr:
            if len(r) > si and r[si].strip().upper() in SYMS:
                row = {"file_date": d.isoformat(), "label": SYMS[r[si].strip().upper()]}
                row.update({header[i]: r[i] for i in range(min(len(header), len(r)))})
                rows.append(row); n += 1
        got += 1
        if got % 20 == 0:
            log("Short interest files: %d read, latest %s with %d of our names" % (got, d.isoformat(), n))
            write_dicts("finra_short_interest_files.csv", rows, ("file_date", "label"))
        time.sleep(0.2)
    write_dicts("finra_short_interest_files.csv", rows, ("file_date", "label"))
    log("Short interest files total: %d files read, %d rows for our names, %d names seen" % (got, len(rows), len({r["label"] for r in rows})))


def pull_short_interest_api():
    rows, fails, ok = [], 0, 0
    for sym, label in SYMS.items():
        body = json.dumps({"compareFilters": [{"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": sym}], "limit": 5000}).encode()
        raw, why = get("https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest", UAS[:2], timeout=60, data=body, extra={"Content-Type": "application/json", "Accept": "application/json"})
        recs = None
        if raw is not None:
            try:
                recs = json.loads(raw.decode("utf-8"))
            except Exception:
                recs = None
        if not isinstance(recs, list):
            fails += 1
            if ok == 0 and fails >= 4:
                log("Short interest query service did not answer without credentials (%s). Skipped." % why); break
            continue
        ok += 1
        for r in recs:
            row = {"label": label}; row.update(r); rows.append(row)
        time.sleep(0.25)
    write_dicts("finra_short_interest_api.csv", rows, ("label", "symbolCode", "settlementDate"))
    log("Short interest query service total: %d names answered, %d rows" % (ok, len(rows)))


# ----------------------------------------------------------------------------- 3. daily short sale volume
def pull_short_volume():
    started = time.time(); rows, got, fails = [], 0, 0
    d = datetime.date.today()
    while d >= SHORT_VOLUME_FROM:                                # newest first, so a run cut short still has recent years
        if d.weekday() < 5:
            if time.time() - started > SHORT_VOLUME_BUDGET:
                log("Daily short volume: time budget used at %s. Earlier days not read." % d.isoformat()); break
            raw, why = get("https://cdn.finra.org/equity/regsho/daily/CNMSshvol%s.txt" % d.strftime("%Y%m%d"), UAS, timeout=60)
            if raw is None:
                fails += 1
                if got == 0 and fails >= 12:
                    log("Daily short volume: the first twelve days all failed (%s). Skipped." % why); break
            else:
                header, rdr = parse_delimited(raw.decode("utf-8", errors="replace"))
                idx = {h.lower(): i for i, h in enumerate(header)}
                si = idx.get("symbol")
                if si is not None:
                    for r in rdr:
                        if len(r) > si and r[si].strip().upper() in SYMS:
                            rows.append({"date": d.isoformat(), "label": SYMS[r[si].strip().upper()], "short_volume": r[idx["shortvolume"]] if "shortvolume" in idx else "",
                                         "short_exempt_volume": r[idx["shortexemptvolume"]] if "shortexemptvolume" in idx else "", "total_volume": r[idx["totalvolume"]] if "totalvolume" in idx else ""})
                    got += 1
                    if got % 250 == 0:
                        log("Daily short volume: %d days read, back to %s" % (got, d.isoformat()))
                        write_dicts("short_volume_daily.csv", rows, ("date", "label"))
        d -= datetime.timedelta(days=1)
    write_dicts("short_volume_daily.csv", rows, ("date", "label"))
    log("Daily short volume total: %d days read, %d rows" % (got, len(rows)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names." % len(SYMS))
    for name, fn in (("Insider trades", pull_insiders),):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, str(e)[:160]))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
