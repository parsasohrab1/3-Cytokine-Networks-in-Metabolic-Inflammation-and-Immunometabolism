"""Versioned cytokine–metabolite prior and the public multi-omics snapshot.

Edge signs come from the cited papers. Dataset rows say which public accession
measures a gene or a named metabolite class. They are not differential calls.
"""

from __future__ import annotations

import hashlib
import json

ENGINE = "immunomet-prior"
ENGINE_VERSION = "1.0.0"

PARAMS = {
    "indirect_factor": 0.55,
    "tissue_factor": 0.35,
    "species_factor": 0.4,
    "direction_credit": 0.2,
    "contradiction_penalty": 24.0,
    "direction_penalty": 6.0,
    "omics_bonus_full": 8.0,
    "omics_bonus_partial": 4.0,
    "aligned_min": 70.0,
    "partial_min": 40.0,
}

TISSUES = ("adipose", "liver", "pancreas")
SPECIES = ("human", "mouse")
LAYERS = ("transcriptome", "proteome", "metabolome")
RELATIONS = {"induces": 1, "inhibits": -1}

GENE_SYMBOLS = ["TNF", "IL1B", "IL6", "CCL2", "IL10", "ADIPOQ", "LEP", "TGFB1", "IFNG", "IAPP"]
SCOPE_RULE_EN = (
    "Whole-transcriptome scope: a catalog gene is treated as measured. "
    "That is not a statement that the study reported it as changed."
)
SCOPE_RULE_FA = (
    "دامنه تمام‌ترانسکریپتوم: ژن کاتالوگ اندازه‌گیری‌شده فرض می‌شود. "
    "این یعنی آن مطالعه آن را تغییرکرده اعلام نکرده است."
)

NODES: dict[str, dict] = {
    "TNF": {"kind": "cytokine", "name_en": "TNF", "name_fa": "TNF", "gene": "TNF"},
    "IL1B": {"kind": "cytokine", "name_en": "IL-1β", "name_fa": "IL-1β", "gene": "IL1B"},
    "IL6": {"kind": "cytokine", "name_en": "IL-6", "name_fa": "IL-6", "gene": "IL6"},
    "CCL2": {"kind": "cytokine", "name_en": "CCL2", "name_fa": "CCL2", "gene": "CCL2"},
    "IL10": {"kind": "cytokine", "name_en": "IL-10", "name_fa": "IL-10", "gene": "IL10"},
    "ADIPOQ": {"kind": "cytokine", "name_en": "Adiponectin", "name_fa": "آدیپونکتین", "gene": "ADIPOQ"},
    "LEP": {"kind": "cytokine", "name_en": "Leptin", "name_fa": "لپتین", "gene": "LEP"},
    "TGFB1": {"kind": "cytokine", "name_en": "TGF-β1", "name_fa": "TGF-β1", "gene": "TGFB1"},
    "IFNG": {"kind": "cytokine", "name_en": "IFN-γ", "name_fa": "IFN-γ", "gene": "IFNG"},
    "PALMITATE": {"kind": "metabolite", "name_en": "Palmitate", "name_fa": "پالمیتات", "gene": None},
    "CERAMIDE": {"kind": "metabolite", "name_en": "Ceramide", "name_fa": "سرامید", "gene": None},
    "SUCCINATE": {"kind": "metabolite", "name_en": "Succinate", "name_fa": "سوکسینات", "gene": None},
    "ITACONATE": {"kind": "metabolite", "name_en": "Itaconate", "name_fa": "ایتاکونات", "gene": None},
    "LEUCINE": {"kind": "metabolite", "name_en": "Leucine", "name_fa": "لوسین", "gene": None},
    "GLUCOSE": {"kind": "metabolite", "name_en": "Glucose", "name_fa": "گلوکز", "gene": None},
    "IAPP": {"kind": "peptide", "name_en": "IAPP", "name_fa": "IAPP", "gene": "IAPP"},
}

NODE_ORDER = list(NODES)

PRIOR: list[dict] = [
    {
        "id": "P01",
        "source": "PALMITATE",
        "target": "TNF",
        "sign": 1,
        "relation": "induces",
        "tissues": ["adipose"],
        "species": ["human", "mouse"],
        "weight": 0.86,
        "claim_en": "Saturated fatty acids engage TLR4 and raise TNF-linked inflammatory signaling in adipose insulin resistance.",
        "claim_fa": "اسیدهای چرب اشباع از راه TLR4 سیگنال التهابی وابسته به TNF را در مقاومت انسولینی بافت چربی بالا می‌برند.",
        "citation": "Shi et al., J Clin Invest. 2006. TLR4 links innate immunity and fatty acid-induced insulin resistance.",
    },
    {
        "id": "P02",
        "source": "PALMITATE",
        "target": "CERAMIDE",
        "sign": 1,
        "relation": "induces",
        "tissues": ["adipose", "liver"],
        "species": ["human", "mouse"],
        "weight": 0.84,
        "claim_en": "Saturated fat raises ceramide in the obesity insulin-resistance model, including liver and fat, and blocking ceramide synthesis relieves that resistance.",
        "claim_fa": "چربی اشباع در مدل مقاومت انسولینی چاقی، از جمله کبد و چربی، سرامید را بالا می‌برد و مهار ساخت سرامید آن مقاومت را کم می‌کند.",
        "citation": "Holland et al., Cell Metab. 2007. Inhibition of ceramide synthesis ameliorates glucocorticoid-, saturated-fat-, and obesity-induced insulin resistance.",
    },
    {
        "id": "P03",
        "source": "TNF",
        "target": "IL6",
        "sign": 1,
        "relation": "induces",
        "tissues": ["adipose"],
        "species": ["human", "mouse"],
        "weight": 0.74,
        "claim_en": "Obese adipose tissue accumulates macrophages and a TNF-linked cytokine program that includes IL-6.",
        "claim_fa": "بافت چربی چاق ماکروفاژ و برنامه سیتوکینی وابسته به TNF، از جمله IL-6، را جمع می‌کند.",
        "citation": "Weisberg et al., J Clin Invest. 2003. Obesity is associated with macrophage accumulation in adipose tissue.",
    },
    {
        "id": "P04",
        "source": "IL1B",
        "target": "IL6",
        "sign": 1,
        "relation": "induces",
        "tissues": ["adipose", "liver", "pancreas"],
        "species": ["human", "mouse"],
        "weight": 0.66,
        "claim_en": "IL-1β sits upstream of IL-6 in the cytokine cascade used to describe metabolic inflammation. This edge is review-level, not a new tissue experiment.",
        "claim_fa": "IL-1β در آبشار سیتوکینی التهاب متابولیک بالادست IL-6 است. این یال در سطح مرور است، نه یک آزمایش تازه بافتی.",
        "citation": "Donath and Shoelson, Nat Rev Immunol. 2011. Type 2 diabetes as an inflammatory disease.",
    },
    {
        "id": "P05",
        "source": "SUCCINATE",
        "target": "IL1B",
        "sign": 1,
        "relation": "induces",
        "tissues": ["adipose", "liver"],
        "species": ["human", "mouse"],
        "weight": 0.82,
        "claim_en": "Succinate augments IL-1β through HIF-1α in activated macrophages. The experiment is LPS-stimulated bone-marrow macrophages, transferred here to adipose and liver myeloid cells, not a resting adipocyte.",
        "claim_fa": "سوکسینات از راه HIF-1α، IL-1β را در ماکروفاژ فعال بالا می‌برد. آزمایش روی ماکروفاژ مغز استخوان تحریک‌شده با LPS است و اینجا به سلول میلوئید چربی و کبد منتقل شده، نه آدیپوسیت در حال استراحت.",
        "citation": "Tannahill et al., Nature 2013. Succinate is an inflammatory signal that induces IL-1β through HIF-1α. PMID 23535595.",
    },
    {
        "id": "P06",
        "source": "ITACONATE",
        "target": "IL1B",
        "sign": -1,
        "relation": "inhibits",
        "tissues": ["adipose", "liver"],
        "species": ["human", "mouse"],
        "weight": 0.88,
        "claim_en": "4-octyl itaconate lowers IL-1β via Nrf2. In the same paper, mouse bone-marrow macrophages did not show a TNF reduction, so no TNF edge is encoded.",
        "claim_fa": "۴-اکتیل ایتاکونات از راه Nrf2، IL-1β را پایین می‌آورد. در همان مقاله ماکروفاژ مغز استخوان موش کاهش TNF نشان نداد، پس یال TNF ثبت نشده است.",
        "citation": "Mills et al., Nature 2018. Itaconate is an anti-inflammatory metabolite that activates Nrf2 via alkylation of KEAP1. PMID 29590092.",
    },
    {
        "id": "P07",
        "source": "GLUCOSE",
        "target": "IL1B",
        "sign": 1,
        "relation": "induces",
        "tissues": ["pancreas"],
        "species": ["human"],
        "weight": 0.85,
        "claim_en": "High glucose induces IL-1β in human islet beta cells. A 2017 erratum exists (PMID 28368291); the prior keeps the published direction and does not reanalyze the figures.",
        "claim_fa": "گلوکز بالا در سلول بتای جزایر انسان IL-1β را القا می‌کند. اصلاحیه ۲۰۱۷ وجود دارد (PMID 28368291)؛ پیشین همان جهت منتشرشده را نگه می‌دارد و شکل‌ها را دوباره تحلیل نمی‌کند.",
        "citation": "Maedler et al., J Clin Invest. 2002. Glucose-induced beta cell production of IL-1beta contributes to glucotoxicity in human pancreatic islets. PMID 12235117.",
    },
    {
        "id": "P08",
        "source": "IAPP",
        "target": "IL1B",
        "sign": 1,
        "relation": "induces",
        "tissues": ["pancreas"],
        "species": ["human", "mouse"],
        "weight": 0.86,
        "claim_en": "IAPP oligomers activate NLRP3 and mature IL-1β. The paper requires a priming step, which glucose metabolism can supply.",
        "claim_fa": "الیگومر IAPP، NLRP3 را فعال می‌کند و IL-1β بالغ می‌سازد. مقاله یک گام آماده‌سازی لازم می‌داند که متابولیسم گلوکز می‌تواند آن را بدهد.",
        "citation": "Masters et al., Nat Immunol. 2010. Activation of the NLRP3 inflammasome by islet amyloid polypeptide provides a mechanism for enhanced IL-1β in type 2 diabetes. PMID 20835230.",
    },
    {
        "id": "P09",
        "source": "ADIPOQ",
        "target": "TNF",
        "sign": -1,
        "relation": "inhibits",
        "tissues": ["adipose"],
        "species": ["human", "mouse"],
        "weight": 0.78,
        "claim_en": "Adiponectin negatively regulates macrophage function, tracked here as restraint of TNF.",
        "claim_fa": "آدیپونکتین کارکرد ماکروفاژ را منفی تنظیم می‌کند و اینجا به‌صورت مهار TNF ثبت شده است.",
        "citation": "Yokota et al., Blood 2000. Adiponectin negatively regulates myelomonocytic progenitors and macrophage function.",
    },
    {
        "id": "P10",
        "source": "IL10",
        "target": "TNF",
        "sign": -1,
        "relation": "inhibits",
        "tissues": ["adipose"],
        "species": ["human", "mouse"],
        "weight": 0.72,
        "claim_en": "In adipose macrophages the IL-10-rich M2 program and the TNF-rich inflammatory program move in opposite directions with obesity. This edge is that opposition, not a recombinant dose-response.",
        "claim_fa": "در ماکروفاژ چربی، برنامه M2 غنی از IL-10 و برنامه التهابی غنی از TNF با چاقی خلاف هم حرکت می‌کنند. این یال همان تقابل است، نه پاسخ دوز یک پروتئین نوترکیب.",
        "citation": "Lumeng, Bodzin, and Saltiel, J Clin Invest. 2007. Obesity induces a phenotypic switch in adipose tissue macrophage polarization.",
    },
]

CONTEXT: list[dict] = [
    {
        "id": "C01",
        "symbols": ["TNF"],
        "tissues": ["adipose"],
        "text_en": "TNF mRNA and protein are elevated in obese adipose tissue, and neutralizing TNF increases insulin-stimulated glucose uptake in fa/fa rats. This is tissue context, not a cytokine–metabolite edge.",
        "text_fa": "mRNA و پروتئین TNF در چربی چاق بالا است و خنثی‌کردن TNF برداشت گلوکز تحریک‌شده با انسولین را در موش fa/fa زیاد می‌کند. این زمینه بافت است، نه یک یال سیتوکین–متابولیت.",
        "citation": "Hotamisligil, Shargill, and Spiegelman, Science 1993. PMID 7678183.",
    },
    {
        "id": "C02",
        "symbols": ["LEUCINE"],
        "tissues": ["adipose", "liver", "pancreas"],
        "text_en": "A branched-chain amino-acid signature that includes leucine separates obese from lean humans and contributes to insulin resistance. Serum BCAA also track liver fat, and MTBLS1051 associates BCAA with lower adipose insulin sensitivity. None of these records is a signed cytokine edge.",
        "text_fa": "امضای اسید آمینه شاخه‌دار، از جمله لوسین، انسان چاق را از لاغر جدا می‌کند و در مقاومت انسولینی نقش دارد. BCAA سرم با چربی کبد هم حرکت می‌کند و MTBLS1051 آن را با حساسیت انسولینی پایین‌تر چربی همراه می‌داند. هیچ‌کدام یال امضاشده سیتوکین نیست.",
        "citation": "Newgard et al., Cell Metab. 2009. A branched-chain amino acid-related metabolic signature that differentiates obese and lean humans and contributes to insulin resistance. Also Cheng et al., PLoS ONE 2015 (E-MTAB-3616) and MetaboLights MTBLS1051.",
    },
]

DATASETS: list[dict] = [
    {
        "accession": "GSE59034",
        "repository": "GEO",
        "layer": "transcriptome",
        "tissues": ["adipose"],
        "species": "human",
        "title_en": "A memory for obesity in adipose tissue",
        "title_fa": "حافظه چاقی در بافت چربی",
        "contrast_en": "Subcutaneous white adipose, obese before RYGB, after RYGB, and never-obese controls (48 arrays).",
        "contrast_fa": "چربی سفید زیرجلدی، چاق پیش از بای‌پس، پس از بای‌پس، و کنترل هرگز چاق (۴۸ آرایه).",
        "citation": "Contributors Arner, Rydén, and Mejhert. GEO series GSE59034. GEO lists citation PMID 30332637.",
        "url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE59034",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": SCOPE_RULE_EN,
        "caveat_fa": SCOPE_RULE_FA,
    },
    {
        "accession": "GSE25401",
        "repository": "GEO",
        "layer": "transcriptome",
        "tissues": ["adipose"],
        "species": "human",
        "title_en": "Adipose tissue microRNAs as regulators of CCL2 production in human obesity",
        "title_fa": "microRNA بافت چربی و تنظیم تولید CCL2 در چاقی انسان",
        "contrast_en": "Abdominal subcutaneous adipose from women across a BMI range (n=56 in the series description).",
        "contrast_fa": "چربی زیرجلدی شکمی زنان در طیف BMI (n=56 در شرح سری).",
        "citation": "Mejhert, Arner, Dahlman, and Arner. GEO series GSE25401. CCL2 production in human obesity is the stated focus.",
        "url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE25401",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": ["CCL2"],
        "mirror_of": None,
        "caveat_en": SCOPE_RULE_EN + " CCL2 is the named focus of the series title.",
        "caveat_fa": SCOPE_RULE_FA + " CCL2 تمرکز عنوان همین سری است.",
    },
    {
        "accession": "E-MTAB-3616",
        "repository": "ArrayExpress",
        "layer": "transcriptome",
        "tissues": ["adipose"],
        "species": "human",
        "title_en": "Subcutaneous adipose expression beside liver fat and serum amino acids",
        "title_fa": "بیان چربی زیرجلدی کنار چربی کبد و اسیدهای آمینه سرم",
        "contrast_en": "Subcutaneous adipose microarray in adults with and without NAFLD.",
        "contrast_fa": "ریزآرایه چربی زیرجلدی در بزرگسالان با و بدون NAFLD.",
        "citation": "Cheng et al., PLoS ONE 2015. DOI 10.1371/journal.pone.0138889. The paper reports higher serum BCAA with liver fat and lower adipose BCAA-catabolism expression. That finding is context for leucine, not a cytokine edge.",
        "url": "https://www.ebi.ac.uk/biostudies/arrayexpress/studies/E-MTAB-3616",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": SCOPE_RULE_EN,
        "caveat_fa": SCOPE_RULE_FA,
    },
    {
        "accession": "GSE48452",
        "repository": "GEO",
        "layer": "transcriptome",
        "tissues": ["liver"],
        "species": "human",
        "title_en": "Human liver biopsies from control through NASH",
        "title_fa": "بیوپسی کبد انسان از کنترل تا NASH",
        "contrast_en": "Liver biopsies across control, healthy obese, steatosis, and NASH, plus a bariatric subset.",
        "contrast_fa": "بیوپسی کبد در کنترل، چاق سالم، استئاتوز و NASH، به‌علاوه یک زیرمجموعه پس از جراحی چاقی.",
        "citation": "Ahrens et al., Cell Metab. 2013. DNA methylation analysis in nonalcoholic fatty liver disease suggests distinct disease-specific and remodeling signatures after bariatric surgery. The paper's expression highlights include PC, ACLY, PLCG1, IGF1, IGFBP2, and PRKCE, not a cytokine panel.",
        "url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE48452",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": SCOPE_RULE_EN + " Ahrens et al. did not highlight a cytokine panel.",
        "caveat_fa": SCOPE_RULE_FA + " Ahrens و همکاران پانل سیتوکین را برجسته نکرده‌اند.",
    },
    {
        "accession": "GSE20966",
        "repository": "GEO",
        "layer": "transcriptome",
        "tissues": ["pancreas"],
        "species": "human",
        "title_en": "Beta-cell-enriched tissue from type 2 diabetes and controls",
        "title_fa": "بافت غنی از سلول بتا در دیابت نوع ۲ و کنترل",
        "contrast_en": "Laser-capture beta-cell-enriched samples, 10 type 2 diabetes donors and 10 non-diabetic controls.",
        "contrast_fa": "نمونه غنی‌شده از سلول بتا با لیزر، ۱۰ اهداکننده دیابت نوع ۲ و ۱۰ کنترل غیردیابتی.",
        "citation": "Marselli et al., PLoS ONE 2010. DOI 10.1371/journal.pone.0011499. Reported highlights include glucotoxicity and oxidative-stress genes, not a cytokine differential panel.",
        "url": "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE20966",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": SCOPE_RULE_EN,
        "caveat_fa": SCOPE_RULE_FA,
    },
    {
        "accession": "E-GEOD-20966",
        "repository": "ArrayExpress",
        "layer": "transcriptome",
        "tissues": ["pancreas"],
        "species": "human",
        "title_en": "ArrayExpress mirror of GSE20966",
        "title_fa": "آینه ArrayExpress برای GSE20966",
        "contrast_en": "Same beta-cell series as GSE20966.",
        "contrast_fa": "همان سری سلول بتا که GSE20966 است.",
        "citation": "ArrayExpress import of GEO GSE20966. Not an independent cohort.",
        "url": "https://www.ebi.ac.uk/biostudies/arrayexpress/studies/E-GEOD-20966",
        "symbols": GENE_SYMBOLS,
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": "GSE20966",
        "caveat_en": "Mirror record. It is not counted a second time as evidence.",
        "caveat_fa": "رکورد آینه است و بار دوم به‌عنوان شاهد شمرده نمی‌شود.",
    },
    {
        "accession": "MTBLS1051",
        "repository": "MetaboLights",
        "layer": "metabolome",
        "tissues": ["adipose"],
        "species": "human",
        "title_en": "Adipose and plasma metabolome beside tissue-specific insulin resistance",
        "title_fa": "متابولوم چربی و پلاسما کنار مقاومت انسولینی بافت‌ویژه",
        "contrast_en": "Subcutaneous adipose and plasma in 42 adults across normal glucose tolerance, prediabetes, and type 2 diabetes.",
        "contrast_fa": "چربی زیرجلدی و پلاسما در ۴۲ بزرگسال با تحمل طبیعی گلوکز، پیش‌دیابت و دیابت نوع ۲.",
        "citation": "MetaboLights MTBLS1051. The record links non-esterified fatty acids and branched-chain amino acids in subcutaneous adipose or plasma to insulin-sensitivity measures.",
        "url": "https://www.ebi.ac.uk/metabolights/MTBLS1051",
        "symbols": [],
        "metabolites": ["PALMITATE", "LEUCINE"],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": "Palmitate is matched only as the non-esterified fatty-acid class named in the record. Leucine is matched only as a branched-chain amino acid. Ceramide, succinate, itaconate, and glucose are not named analytes here.",
        "caveat_fa": "پالمیتات فقط به‌عنوان رده اسید چرب غیراستریفیه نام‌برده در رکورد جور می‌شود. لوسین فقط به‌عنوان اسید آمینه شاخه‌دار. سرامید، سوکسینات، ایتاکونات و گلوکز آنالیت نام‌برده این رکورد نیستند.",
    },
    {
        "accession": "MTBLS653",
        "repository": "MetaboLights",
        "layer": "metabolome",
        "tissues": ["plasma"],
        "species": "human",
        "title_en": "Serum metabolome during calorie restriction, paired with adipose expression",
        "title_fa": "متابولوم سرم در محدودیت کالری، جفت با بیان چربی",
        "contrast_en": "Six-week calorie restriction in overweight and obese adults. Metabolomics are serum, urine, and feces, not an adipose biopsy.",
        "contrast_fa": "شش هفته محدودیت کالری در بزرگسالان دارای اضافه‌وزن و چاق. متابولومیکس سرم، ادرار و مدفوع است، نه بیوپسی چربی.",
        "citation": "MetaboLights MTBLS653. Serum branched-chain amino acids are part of the insulin-sensitivity association. Shown in the catalog only. Plasma does not match an adipose, liver, or pancreas hypothesis edge.",
        "url": "https://www.ebi.ac.uk/metabolights/MTBLS653",
        "symbols": [],
        "metabolites": ["LEUCINE"],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": "Systemic biofluid. It is not used as tissue-edge evidence.",
        "caveat_fa": "مایع زیستی سیستمیک است و شاهد یال بافتی حساب نمی‌شود.",
    },
    {
        "accession": "PXD024734",
        "repository": "PRIDE",
        "layer": "proteome",
        "tissues": ["adipose"],
        "species": "human",
        "title_en": "Proteomes of human visceral and subcutaneous adipocytes",
        "title_fa": "پروتئوم آدیپوسیت احشایی و زیرجلدی انسان",
        "contrast_en": "Subcutaneous versus visceral adipocytes in obesity.",
        "contrast_fa": "آدیپوسیت زیرجلدی در برابر احشایی در چاقی.",
        "citation": "Hruska et al., J Clin Endocrinol Metab. 2021. PMID 34669916. DOI 10.1210/clinem/dgab756.",
        "url": "https://www.ebi.ac.uk/pride/archive/projects/PXD024734",
        "symbols": ["ADIPOQ", "LEP"],
        "metabolites": [],
        "focus_symbols": ["ADIPOQ", "LEP"],
        "mirror_of": None,
        "caveat_en": "Only abundant adipokines are attached. Cytokine proteins are not asserted for this snapshot.",
        "caveat_fa": "فقط آدیپوکاین‌های فراوان وصل شده‌اند. پروتئین سیتوکین برای این تصویر لحظه‌ای ادعا نمی‌شود.",
    },
    {
        "accession": "PXD051911",
        "repository": "PRIDE",
        "layer": "proteome",
        "tissues": ["liver"],
        "species": "human",
        "title_en": "Deep proteome profiling of metabolic dysfunction-associated steatotic liver disease",
        "title_fa": "پروتئوم عمیق کبد چرب مرتبط با اختلال متابولیک",
        "contrast_en": "Human liver biopsies and plasma in MASLD. Public in PRIDE on 2025-03-05.",
        "contrast_fa": "بیوپسی کبد و پلاسمای انسان در MASLD. انتشار عمومی در PRIDE در ۲۰۲۵-۰۳-۰۵.",
        "citation": "PRIDE PXD051911. Listed as the liver proteome resource for this snapshot.",
        "url": "https://www.ebi.ac.uk/pride/archive/projects/PXD051911",
        "symbols": [],
        "metabolites": [],
        "focus_symbols": [],
        "mirror_of": None,
        "caveat_en": "No cytokine protein is attached. Cytokine proteins are often below detection, and this snapshot does not assert them.",
        "caveat_fa": "هیچ پروتئین سیتوکینی وصل نشده است. پروتئین سیتوکین اغلب زیر حد آشکارسازی است و این تصویر لحظه‌ای آن را ادعا نمی‌کند.",
    },
]


def _digest(payload: dict) -> str:
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def prior_snapshot() -> str:
    edges = [
        {key: edge[key] for key in ("id", "source", "target", "sign", "weight", "tissues", "species")}
        for edge in PRIOR
    ]
    datasets = [
        {
            "accession": item["accession"],
            "layer": item["layer"],
            "tissues": item["tissues"],
            "symbols": item["symbols"],
            "metabolites": item["metabolites"],
            "mirror_of": item["mirror_of"],
        }
        for item in DATASETS
    ]
    return _digest({"engine": ENGINE, "version": ENGINE_VERSION, "edges": edges, "datasets": datasets})


def parameter_hash() -> str:
    return _digest({"engine": ENGINE_VERSION, "params": PARAMS})


SNAPSHOT_ID = prior_snapshot()
PARAMETER_HASH = parameter_hash()


def public_datasets() -> list[dict]:
    rows = []
    for item in DATASETS:
        rows.append(
            {
                "accession": item["accession"],
                "repository": item["repository"],
                "layer": item["layer"],
                "tissues": item["tissues"],
                "species": item["species"],
                "title_en": item["title_en"],
                "title_fa": item["title_fa"],
                "contrast_en": item["contrast_en"],
                "contrast_fa": item["contrast_fa"],
                "citation": item["citation"],
                "url": item["url"],
                "focus_symbols": item["focus_symbols"],
                "metabolites": item["metabolites"],
                "mirror_of": item["mirror_of"],
                "caveat_en": item["caveat_en"],
                "caveat_fa": item["caveat_fa"],
                "counts_as_evidence": item["mirror_of"] is None and item["tissues"] != ["plasma"],
            }
        )
    return rows


def context_for(symbols: set[str], tissue: str) -> list[dict]:
    rows = []
    for note in CONTEXT:
        if tissue not in note["tissues"]:
            continue
        if symbols.isdisjoint(note["symbols"]):
            continue
        rows.append(note)
    return rows
