"""Qualify the canonical directory candidate against the exact retained 25-pack public runtime.
No Azure credentials, publisher request, public deployment or prior artifact mutation.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[1]
MARKER="1693a7b36999e74749741e028fa1f6f7c07ce1b00a8fe1269b410985f7ca84ae"
DEPLOYED="197a0e86cb0266516b13f21be273a44f3621375f"
BASE_ASSETS={"product/product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf",
             "product/index.html":"ec125193c4850b5cef66300c373a2ebbbdd3fa220517ceec79981079a793c0cb",
             "product/product.js":"aa1ecb46d9a1edafd3269ebce9e88568dd75ff2b870addd5ead485affa878a60",
             "product/client.css":"2d3ebb13e18628ef8964f132b8d0d1e5d833170729024ee64b7c0de37714bbcf"}
CANDIDATE_ASSETS={"product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512",
                  "product/index.html":"f8f307803d6ecb3fe919ef4418d56ccb62a9fbea21d5a2e6355b12a92692308f",
                  "product/product.js":"e157e2222b7709a1604b15ab047ab1e79780c78b0cb599af4afa80be85b8aeb0",
                  "product/client.css":"c32c4a2179d1bbe520a538b792d6a48321fe43da4c1bffae97be94b52018b582"}
TEST_BLOB="2f77c4c43ae90861696a8a5de15f12c3845d7f5b"
# A separate exact candidate profile keeps historical acceptance reproducible.
PORTFOLIO_ENFORCEMENT_ASSETS={
    **CANDIDATE_ASSETS,
    "product/index.html":"9fc7cab5e3e0d130e31116d77e1381cfc0b154cf9c3a4687ecb802e6468ce99b",
    "product/product.js":"5b1ace7722dd89091a8b74dc4c9dd5009b425064ed52aa7e2fae0c61662988d7",
}
PORTFOLIO_ENFORCEMENT_TEST_BLOB="c185d9ed84aa9995eaa22613940d77e447c4a6f0"
# Exact ASC bounded-readiness candidate, independent of prior accepted profiles.
ASC_BOUNDED_ASSETS={**PORTFOLIO_ENFORCEMENT_ASSETS,
    "product/index.html":"1793af9e6a46a472faed3a50aa0a6560a8af53e80934a04c5e4d0ac371a052df",
    "product/product.js":"2376586f6ca9d37abd9116ed6dd37fd2ab72c1908e495ee6fa3fce637ca6a34d",
}
ASC_BOUNDED_TEST_BLOB="07cfed7da5b8d4f3e8c6f9fe28bcee005020ede3"
# Exact HHA retry candidate; all existing source and asset pins remain binding.
HHA_RETRY_ASSETS={**ASC_BOUNDED_ASSETS,
    "product/index.html":"e75e8b29eab15a41506e242b58a14eab41e45c8ac52a813c3fe5b7a360df45bc",
    "product/product.js":"75a342c4f5737d8c4b104360035e94b984d210f4f70debe2811918be010a1042",
}
HHA_RETRY_TEST_BLOB="3bba698db2fb23379a8249baafac93aa20ba17f1"

# Exact nursing date-context defaults, preserving the tested HHA and ASC candidate gates.
NURSING_DATE_DEFAULT_ASSETS={**HHA_RETRY_ASSETS,
    "product/index.html":"1228aebbc1ff18bf2fd1e3efc7d75d53c1b49f96b7985c9a15dbd54df225731a",
    "product/product.js":"1fc5cef98a289009f7d9d30a067fe0185f8ff746d5379cf87e775c0f57f95ccf",
}
NURSING_DATE_DEFAULT_TEST_BLOB="38a979220d1331cbb557d99fd6f5c01613baa113"

# Exact source-link candidate against the already deployed #621 public runtime.
NURSING_DATE_LINKS_ASSETS={
    "product/index.html":"a2b996588ee6181a3ac4e91de898eab4cd15c4bb70f162b59053ae303dc90af2",
    "product/product.js":"889ff427aa56019532a0eacce32f7bbedc5a35af9931750701b75d78ba02a47e",
}
NURSING_DATE_LINKS_TEST_BLOB="34a4de24c7df543dd2a9a951778b09dc2d52a003"
NURSING_DATE_LINKS_BASE="14b84e401602dbe388558c3f6718732722de631b"
NURSING_DATE_LINKS_BASE_MARKER="f94272125096db69f4f17f344740c397c431c525f7d5df7e404e6d93ed7f4e11"

# Exact pinned source for the bounded same-tag investigation candidate.
NURSING_SAME_TAG_ASSETS={
    "product/index.html":"00fff08997a497c83ed3a1e5d706213d5989187d5709ded1364854bbe06d4b3f",
    "product/product.js":"ed7ad1b14ee63d34225ffa83d7db5adf97eb6095f0e589274a8aa8eac5016a6b",
}
NURSING_SAME_TAG_TEST_BLOB="3f65dbbf7216c4ec513aa156900d6f37b1c6b1fc"
NURSING_SAME_TAG_BASE="da8068172f9f06d656225e0b8788a876af323e71"
NURSING_SAME_TAG_MARKER="49ab1a9626ee574cecda9b9a09636415d0eb9283b4fff3aa7f7055f7fe4216b8"

# Exact two-record candidate over the separately guarded #624 product.
NURSING_COMPARISON_ASSETS={
    "product/index.html":"0876b79a639ca75f36f4d6a8bbf03a1d63ad3da7e25ed4452c4ab16ac68e3fe2",
    "product/product.js":"c99609a7444e581d502d212aaa27b37974d60df9814df79176e6661aab06a1cd",
}
NURSING_COMPARISON_TEST_BLOB="db8b9afa9ff5b803710125aec8bb2bf5f5ecc0be"
NURSING_COMPARISON_BASE="d3c442ac30c2f5c39839064385db0bdaa05ccb2d"
NURSING_COMPARISON_MARKER="6f488163a701d699353e6d5714828a3fd40fa5c310bd58d39a4923bd369747b0"
# Exact plain-language severity candidate over the admitted, guarded #625 bundle.
NURSING_SEVERITY_ASSETS={
    "product/index.html":"c076c7e1db6e2cd0f74550c95a3016eaa1d321b4b0b1cceafbc95eb977e60821",
    "product/product.js":"e0fd7ede97175bd791470cdf83befb900c7151cc18a1f445b1703c51af3b57e3",
}
NURSING_SEVERITY_TEST_BLOB="a25c41aca18f9898ea59304fa908b328455f4004"
NURSING_SEVERITY_BASE="060f47c32ac2f7cc3269f8f2a3de5322fe26a0f8"
NURSING_SEVERITY_MARKER="f44bfe3f193f20aeedaa2a62157d73883550053caa5ab392633264892c28cdd9"

NURSING_BOOKMARKS_ASSETS={
    "product/index.html":"b4c8cf2208d676b20aa16fdfdf4cd178703541ab20f01158e64115290df864b3",
    "product/product.js":"dfe2f53b55f592010898b8c14a0d80347d37b467f3efbca488029253c588c006",
}
NURSING_BOOKMARKS_TEST_BLOB="b026de8e745d9efe305f18a916b50c7d6624f617"
NURSING_BOOKMARKS_BASE="2ef37048fcde953c512d8503f6a56dc86c462345"
NURSING_BOOKMARKS_MARKER="e3d2f2e7b618b04d06fe635446833aa12a26671b5c7ceef2f615440c3c241765"

NURSING_CHRONOLOGY_ASSETS={
    "product/index.html":"20618c628a80b9fa355526f7abebe7f2a9e38ac6eb11ed67154aefd8b8ae69a1",
    "product/product.js":"06fd0e204ac530ad460867c300f02ec8508441ce2f000477e4189cd2b83ddbf1",
}
NURSING_CHRONOLOGY_TEST_BLOB="700cd922aea5a0286792d800fd5c629b7601b8c9"
NURSING_CHRONOLOGY_BASE="eed82a0a202b25287bc69a52657e3a264961a471"
NURSING_CHRONOLOGY_MARKER="747008271450cca0ec3367d6d605f64baceb819bb99782f5fa600eaee66414a6"
NURSING_CHRONOLOGY_MANIFEST="5f2122945c336fcf38e4ad99bf8ec43cb3a2749f30ce7f5a04a437962823b7cc"
ORGANIZATION_DATES_ASSETS={
    "product/index.html":"826058de4e981006534499152e647a11433c52fb2b68e90ea43605c96c82e7c4",
    "product/product.js":"62771bfe0ec34cf2a4014c27eb77c973eae06045598824bdd7f2dc8280df196e",
}
ORGANIZATION_DATES_TEST_BLOB="860e754501d8857c454bf1b496e85bdc1dfd5b46"
ORGANIZATION_DATES_BASE="3d3aee1507377f134f394b83326de9476835290b"
ORGANIZATION_DATES_MARKER="73b02df98ec037331edd465327df509da7bf3e19fb342e7b31be9cd10ad89319"
ORGANIZATION_DATES_MANIFEST="c7e97b8b960b2973f8cb96c1860ade318658c1b5f541765a2e700429a5b19c73"
HOSPITAL_TIMELINE_ASSETS={
    "product/index.html":"4a2c2d8933bc656beb95d8b372cd3ee29532f8bf9a5c660a1b0950a092a59360",
    "product/product.js":"33efa7aa5d90343c14fcc3e948f3e63ab3137f5be5da2a0a8bb68a02e473f04f",
}
HOSPITAL_TIMELINE_TEST_BLOB="3e43c88f14dd78092d8feb8a795df782bdc0b1f5"
HOSPITAL_TIMELINE_BASE="11ce970cd608bc8d00b2fe3ebd24ae99575e57ff"
HOSPITAL_TIMELINE_MARKER="bef782133ce60df829bb6704fe97b673d7ac5f35fadecd09419917a91311d8ec"

# Exact scoped-composite #631 artifact and this comparison's two overlays.
SAVED_NURSING_DATES_ASSETS={
    "product/index.html":"e536603161eb178989c69b708fec870f22d468bc9cbe5481d3b1e3dd7b3e32a3",
    "product/product.js":"a18fd7852efa2a8515469895d28b5b8d6250c1b2d1cf0160a0c01d1cf5b13976",
}
SAVED_NURSING_DATES_TEST_BLOB="8aaef77950ddc72b01f55bdd1e48d5f527df47a4"
SAVED_NURSING_DATES_BASE="879b35e319957cc8ea9869b4662d498efb896b7b"
SAVED_NURSING_DATES_MARKER="47a58da9d8172e85e3d18c38d11215ef9b03f66772d72e14ce44cbfb44285de9"
SAVED_NURSING_DATES_MANIFEST="ba74132142eae888ad8a956868b15bfc91f6f592799368622a9bec8041271133"

# Exact #633 sealed deployment artifact 16296100405, independently rehashed.
REGULATORY_HANDOFF_ASSETS={
    "product/index.html":"5907269c665d2fe1da35fcff1c7ca097337b9ddcaf6474dc470316baffd998ca",
    "product/product.js":"1e46677cda5adcf83def8b86ad6c639aa84dff193ac1e28d4c1159bec9f52d7c",
}
REGULATORY_HANDOFF_TEST_BLOB="346ff7423f05e62501b37328d784b4f37ef3e2fd"
REGULATORY_HANDOFF_BASE="8242c5027728d165cb766209ad6ed08c95b01cab"
REGULATORY_HANDOFF_MARKER="e0c523e7298f8eb110d03100df39830f241ebb56b68bb06518e3f5ddc2fbf696"
REGULATORY_HANDOFF_MANIFEST="90c9ee80dfa337cda16b31f8d87f8914a9c3248a65d3e5da0b70b049427527db"

# Cumulative #634 + facility brief check from the fully checked #633 sealed runtime.
NURSING_BRIEF_ASSETS={
    "product/index.html":"2ce94e78c49f34ffa86071bcc783222b9eff158fa183353c3537d4a2d358e4f6",
    "product/product.js":"e7d3f22f2407a15dce8247df761530d0494426b33e62e759f8dbedbf36a4deba",
}
NURSING_BRIEF_TEST_BLOB="1cfad5a594f32d11f02df654b91692801c6b3d3a"
# Same sealed #633 inventory; one new exact same-repository candidate.
NURSING_BRIEF_CYCLE1_ASSETS={
    "product/index.html":"4776053c24085b4eb2e807a6abd4f212147c2ccffe9d11209bb001919375f8c2",
    "product/product.js":"8730b7835c07aa1dad979d1a2581232f185cd9c6cae3845aed6d2e794afc6f89",
}
NURSING_BRIEF_CYCLE1_TEST_BLOB="0c7e884a900c49d9954e22ccf4daf7925d082eb7"
# Combined report retains the same exact sealed #633 inventory and all prior checks.
COMBINED_NURSING_REPORT_ASSETS={
    "product/index.html":"6042c336ce6367e4425f019c17b7a1b875e3cdaabfcbe56f122b8303f0f63d58",
    "product/product.js":"8c32bd9f2f2eb9d8c33b94a130c17a55cd862da0d633c8a7c7e9a376f302e928",
}
COMBINED_NURSING_REPORT_TEST_BLOB="31d9dee4db113e43c75890e1a878d87c98b42b49"
# Same independently pinned #633 sealed runtime, exact mixed report successor overlays.
MIXED_PROVIDER_REPORT_ASSETS={"product/index.html":"1bc8fa65ddae955507e088ffb342c915513f0555dba3d94d94ea7398227e684f","product/product.js":"ec177f69b0170de437887b4fe964f845991f67dc3b7bff57bfbe5bb6b553f4ae"}
MIXED_PROVIDER_REPORT_TEST_BLOB="74892d551a1b350362c7600587f21b5e2c4c052e"
# Exact #638 deploy archive 16354043217, independently rehashed.
HOSPITAL_EVIDENCE_BRIEF_ASSETS={"product/index.html":"6e21875b89caae18c260be622e8f7b6b68c1ffe8b5315c837b211bcc0ffa1ffc","product/product.js":"77b896583e79b9145e0cccc4fe8f7ac1ddc7849217d668e5debea3119575426a"}
HOSPITAL_EVIDENCE_BRIEF_TEST_BLOB="a1038dd67c815bff47669eaad50637138532073d"
HOSPITAL_EVIDENCE_BRIEF_BASE="f18d247c6c43509783fc22f2a47c6e696eba4cb4"
HOSPITAL_EVIDENCE_BRIEF_MARKER="26471c716be3114070f4f741690636fedd953f3168c0d5c83e684d2b481e5be7"
HOSPITAL_EVIDENCE_BRIEF_MANIFEST="c546c2c8117c28ffe79da4a2a0f8bb84728b16a8a594d6e18514dfcbe924c791"
HOSPITAL_SURVEY_KEYS_ASSETS={"product/index.html":"41340534227ac687d86ffc6b20d46721954ed5a00a7c43bc609faed918dacf65","product/product.js":"a51e3fe4bccb3596bfe447e5fac598f67cb8a81fe22f5d8e5d845ed5e7ce33c5"}
HOSPITAL_SURVEY_KEYS_TEST_BLOB="691a34c99282062fa499587ee80d40a6fd309cb4"
HOSPITAL_SURVEY_KEYS_BASE="c8a1faa46836885c715331f2a2e6b34b5576a384"
HOSPITAL_SURVEY_KEYS_MARKER="e577407805de43ff5bdabd3d0abe303abf2b68a0695af8fff601068ec73fd306"
HOSPITAL_SURVEY_KEYS_MANIFEST="4e8fbe4126468082760b9e64b59df45c55f40fb00427b61d95afce9f9b78e75b"

# Exact #640 accepted canonical Pages artifact 16363844959.
HOSPITAL_HPT_BRIEF_ASSETS={"product/index.html":"ed843c6abe940a0ef2fee46c5f29e1d496dfd172fa8b6216eafe0a562113d456","product/product.js":"c913d67d7d2216eb41ced0eb03ba0bc340300ee1e2b1a1a2acb236037e81b14f"}
HOSPITAL_HPT_BRIEF_TEST_BLOB="6d75cc15ab4858829b8a79d6d3a5437a6f1202d2"
HOSPITAL_HPT_BRIEF_BASE="5c2ccaaee77c992fe1eb083a5b395d93d5d6c90a"
HOSPITAL_HPT_BRIEF_MARKER="c518e6ce8573ead63788716c9accb4e7638ad95aa9e7aa06508687b705849a10"
HOSPITAL_HPT_BRIEF_MANIFEST="1f968bdc8d324b409b90a27696e64200cf585103609912458311bd447d9c36c7"
PUBLIC_NOTICE_ROW_ASSETS={"product/index.html":"1e01e86484759ccf4381e532510c9b96c63a0723d0097e7389c3165d17085d8f","product/product.js":"178fe1ce192566dab0352693324b8eaf46b6f2fb7ed2be0e225b07fe175a9730"}
PUBLIC_NOTICE_ROW_TEST_BLOB="42d6723132ad3355d6dcfc82339e0fcf896826c9"
PUBLIC_NOTICE_ROW_BASE="a6c7179c85553ee0afe2ff651859ff9393d2fd5c"
PUBLIC_NOTICE_ROW_MARKER="466108b9293e13bcb941bd13320c49bc06a8c9c6885cbda6ed101870169e9006"
PUBLIC_NOTICE_ROW_MANIFEST="646ad9178e849b221a462ab33cc8f8d17c0f15fe7cab19efa115b97aa1a0ae05"

# Exact #643 sealed runtime for the HHA source-key candidate; no production promotion.
HHA_EXACT_SURVEY_ASSETS={"product/index.html":"e2a5742af0075c55b2fbb543b454f79f67b744bf975335345a33ee3ce898749d","product/product.js":"c90823063b2ac23b0c2bf2a3aaae58846854a4e607d1a706de3ad39e2979bee5"}
HHA_EXACT_SURVEY_TEST_BLOB="4e2b35fae83eff78cff37b0b518c8e670a8f71e7"
HHA_EXACT_SURVEY_BASE="2dda840562791cd4624728df8faac046c86c2088"
HHA_EXACT_SURVEY_MARKER="80e3cbd959738eb00c65a1ff08c3cc8008cada558f607f4f00b82a298a1c40aa"
HHA_EXACT_SURVEY_MANIFEST="6a547b96de98003df9fd84f3546d75360f8acd2cdbce699f424bf8c8ec8f775c"

# Exact #645 sealed runtime for the Hospice source-key candidate; no public promotion.
HOSPICE_EXACT_SURVEY_ASSETS={"product/index.html":"6aee6f8a57564bccd55da1705515088a1e8132d9c2cb266e2064ed0fb54db4b3","product/product.js":"e1844ba854baaeeb78f81896e89c2fc28ef8c4d9003394d61e1fcac15bf565f4"}
HOSPICE_EXACT_SURVEY_TEST_BLOB="9d14415400815b5dcfc40a35420959b71509ea89"
HOSPICE_EXACT_SURVEY_BASE="f1b221029404cd539aedb3dcee21f68a71ff77a3"
HOSPICE_EXACT_SURVEY_MARKER="6ef22791d4501ad755c17ef3799e615d8fc4d692853042d8613020729a57deba"
HOSPICE_EXACT_SURVEY_MANIFEST="fd9ecdf990da8ad5c4e475c4a819ebfbd1a602b938e556e10922f72ecb87a7c6"

# Exact #647 sealed public runtime and checked CAH candidate asset pins; no deployment.
CAH_EXACT_SURVEY_ASSETS={"product/index.html":"84dec1a069e56f4c2a44fad3580569ddabb4ddd20a85e2640996d91f6574f909","product/product.js":"1fd3abbfb2e3fc50bf1e681134821812e2fcd95dbd1a055f14132eb1c732e9c0"}
CAH_EXACT_SURVEY_TEST_BLOB="b2c13b4940045a1c04a21f5d4480820449b48198"
CAH_EXACT_SURVEY_ORACLE_BLOB="246d4d95e7d2024cf7bb6430ab5ef40d8c476719"
CAH_EXACT_SURVEY_BASE="9920e0ee36707f3ff57cc44e830154682a2d785a"
CAH_EXACT_SURVEY_MARKER="9b40a5b25238555aa06a63dac4298ad2493b35d231fc7eca87dc54df18de4ca4"
CAH_EXACT_SURVEY_MANIFEST="935ec0b402a0728e0f34884921f65771142c5fd03af441c4e9dbfaa89c7042a9"
CAH_EXACT_BASE_ASSETS={**HOSPICE_EXACT_SURVEY_ASSETS,"product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512","product/client.css":"c32c4a2179d1bbe520a538b792d6a48321fe43da4c1bffae97be94b52018b582"}
# OPO remains on the admitted FS-021 projection; pinned #648 public baseline.
OPO_EXACT_SURVEY_ASSETS={"product/index.html":"763a9c0d96a11b480b99859625555dcc8454e8d5507cebb0d50ee87c513a0283","product/product.js":"3e996f3565878b0db53ac3ae25400beae74b5741350e4b7e32925b5f2fe093e9"}
OPO_EXACT_SURVEY_TEST_BLOB="c004a63acb6f0af0e991d1a87ef2f21a50b7e4b9"
OPO_EXACT_SURVEY_ORACLE_BLOB="d84fd39bbeaff670c643f0d98f75f45631229fcf"
OPO_EXACT_SURVEY_BASE="34a79696fb09540cbc1e054996d9bddc3baa88c2"
OPO_EXACT_SURVEY_RUN="48567701637"
OPO_EXACT_SURVEY_MARKER="3c59e01b33501b94f0dce05f62b392fdae4d5bab8bf7ae3f40266bc3253f7ef9"
OPO_EXACT_SURVEY_MANIFEST="7fd053c63e01621bc67b9d6ee97b686fa239f7ffdb867957b6e6fe297d98c73e"
OPO_EXACT_BASE_ASSETS={**CAH_EXACT_SURVEY_ASSETS,"product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512","product/client.css":"c32c4a2179d1bbe520a538b792d6a48321fe43da4c1bffae97be94b52018b582"}

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

# Exact OPO bookmark overlay on accepted #649; prior profiles remain unchanged.
OPO_BOOKMARKS_BASE="b277ad46936d0243ac1e2c765d5b4bb7f793056b"
OPO_BOOKMARKS_RUN="48592769564"
OPO_BOOKMARKS_MARKER="dc6d4ea3351197dd86d9ef81cf7b0c706a5d7950f9b1b10a59d2536f45dbbe14"
OPO_BOOKMARKS_MANIFEST="bbc740683ac8b8fb4ea68f03b4b9f0373b11edd8d4f4e3ff92a46c9d3ce0f58b"
OPO_BOOKMARKS_BASE_ASSETS={**OPO_EXACT_BASE_ASSETS,**OPO_EXACT_SURVEY_ASSETS}
OPO_BOOKMARKS_ASSETS={
    "product/index.html":"155acdcbb1b18cc3d8c90f1737eebc4c93959a5d6213dc0b6bfa412d773ed601",
    "product/product.js":"33e280b37477f0c6b6db63a0b3288c08aaa4ebbc3eaf2b6e9d3e06799109b1e5",
    "product/client.css":"a82e3aa3167ac1a36bc1556e04aa3b7214e638c96768417ba2940606d30e0b1b",
}
OPO_BOOKMARKS_TEST_BLOB="f08649e5fd56c0e8f8f4123a595669c2767f2b4f"

# Exact saved cross-program comparison on live-accepted #651.
SAVED_SURVEY_BASE="193a1d74f9a732b9869611a1e7b3ac5ecee32c8a"
SAVED_SURVEY_RUN="48622760327"
SAVED_SURVEY_MARKER="9fd7cfc5a0f5eb9e920ccb9d1ce733c995e39e4a681cf4567beeba988266a80e"
SAVED_SURVEY_MANIFEST="b112b8f5ce271b5b3677f5651443fe9003e684bf0916e0eb266e4116dbda1137"
SAVED_SURVEY_BASE_ASSETS={**OPO_BOOKMARKS_BASE_ASSETS,**OPO_BOOKMARKS_ASSETS,
    "product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512"}
SAVED_SURVEY_ASSETS={
    "product/index.html":"e5a8b4939f411a07484d55d3c4b09f7be73b68378e9015ac25d7402ae9738f98",
    "product/product.js":"d3260089ee9d64333c37daaf95ba1e7859d857c1592168b5634a4acefd422ad9",
    "product/client.css":"63ece2cf1edaba071e1f1998b269e10e18ffca854c3293aba2e644974c173c49",
}
SAVED_SURVEY_TEST_BLOB="b6578d0ce1f74f6d5d64eaf87236e44f6a036927"

# Exact #652 production seal for the native HHA/hospice survey-registry round trips.
HOME_SURVEY_REGISTRY_BASE="58a0f92cef87ed29b2dcff8baf25ff3cf2033008"
HOME_SURVEY_REGISTRY_RUN="48640092588"
HOME_SURVEY_REGISTRY_MARKER="9372bc93c12ab2be0eaeb06a1605768284c220ab6ed96c01709a64e1f344ba58"
HOME_SURVEY_REGISTRY_MANIFEST="984deaaa6d4917ba5004b8a5540cc99f8fe8166b7f110c703d7d1c8ebc02f425"
HOME_SURVEY_REGISTRY_BASE_ASSETS={**SAVED_SURVEY_ASSETS,"product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512"}
HOME_SURVEY_REGISTRY_ASSETS={
    "product/index.html":"34422759c16bd0c5ab7456d7057d83789e69acaa810a426f29f2ab7f65d95d7e",
    "product/product.js":"7fec5e7cc50e1a6982b0bc36e872cdaace65b95623ef71b2967961c5d4a73d05",
}
HOME_SURVEY_REGISTRY_TEST_BLOB="9a47fb38f86eaf0027b00a7f8395ca1e326e71ad"
HOME_SURVEY_REGISTRY_ORACLE_BLOB="f59ac21b98c536f6f5b21c6edae7d7bf6c2dae78"

# Exact #653 production seal for saved historical notice comparison.
SAVED_NOTICE_REVIEW_BASE="8ccdf808f8cd33e3f985ccca18af16d0050fc501"
SAVED_NOTICE_REVIEW_RUN="48666991082"
SAVED_NOTICE_REVIEW_MARKER="ddd24851dd483fcab70c86e6d74c8f46ba9ab8bc1adc28dad2dd85fe6d71bcaa"
SAVED_NOTICE_REVIEW_MANIFEST="d1be418783988ca68e7424224140c982427dcd10503a3ebb85383637c898daca"
SAVED_NOTICE_REVIEW_BASE_ASSETS={**HOME_SURVEY_REGISTRY_BASE_ASSETS,**HOME_SURVEY_REGISTRY_ASSETS}
SAVED_NOTICE_REVIEW_ASSETS={
    "product/index.html":"26a42b4f297ee3d30871daef70207f733b159387ca9f8a3c9f6284cbc354dca7",
    "product/product.js":"3f709717ac5cba0cce1773b0a7072a343e5db9719ad1bd72ad2c524870d68144",
}
SAVED_NOTICE_REVIEW_TEST_BLOB="ca43ebdb8025202f49cf819dde0e7b8ccec745f6"
SAVED_NOTICE_REVIEW_ORACLE_BLOB="a456cbb7c684269b674db15780b75cd914b075ef"

# Exact #654 public release; the home-care brief cannot restore another base.
HOME_CARE_BRIEF_BASE="f490da14041fab8ef688b68fe08e33220ea01d5a"
HOME_CARE_BRIEF_RUN="48682307871"
HOME_CARE_BRIEF_MARKER="ee49035dff20850c6c54bcc865312a794e9839278d9e47553dd02b8c28fc5aa0"
HOME_CARE_BRIEF_MANIFEST="90505da51a0429532fd90eb82c66831095a51f988a74516723945d37437d2041"
HOME_CARE_BRIEF_BASE_ASSETS={**SAVED_NOTICE_REVIEW_BASE_ASSETS,**SAVED_NOTICE_REVIEW_ASSETS}
HOME_CARE_BRIEF_ASSETS={
    "product/index.html":"be18189a686fe357e16329621bb28b62fd4373f4a13e4e73abdb8b0a9c23648e",
    "product/product.js":"78c36ba0460d11afe8e0b2cb69e9cbcdd74b1b4329a2d9a69c97f8005bd5f1c5",
}
HOME_CARE_BRIEF_BROWSER_BLOB="72f539c0546fc5aea9444fd04646af3f857462e0"
HOME_CARE_BRIEF_ORACLE_BLOB="2cccf8ed602a0f469fc00ccbeb755b8ad52a2188"

# Exact #655 corrected public release. Only the isolated #656 profile uses it.
HOSPITAL_NOTICE_BASE="cf1b3a02163020fe8b6cdba804e96e9eb3e53aaa"
HOSPITAL_NOTICE_RUN="48705410601"
HOSPITAL_NOTICE_MARKER="1890a2558e1a52e29b6fbc10e008ea09f0c65698ae72454dcae794ff4502ad79"
HOSPITAL_NOTICE_MANIFEST="9cac24117c33ae5b3aa87552b984af212a5bb498c46c03c2f6d2fb4038574c15"
HOSPITAL_NOTICE_BASE_ASSETS={**HOME_CARE_BRIEF_BASE_ASSETS,**HOME_CARE_BRIEF_ASSETS}
HOSPITAL_NOTICE_ASSETS={
    "product/index.html":"2caf38b0e16531741d908c93f529f017b36f2ecb8f369c72509e42d4b24b960e",
    "product/product.js":"786656a279fcdbefcd96e7831ed4efe003470825575479f372526e2b498a5152",
}
HOSPITAL_NOTICE_TEST_BLOB="a145a47da74f129f856c3252c7376c39417cdb5b"

# The #658 exact group profile uses only the independently accepted #656 seal.
CLIA_GROUP_BASE="ba3e3b389d1231840fef41f1becb7be06b1a58ef"
CLIA_GROUP_RUN="48723945045"
CLIA_GROUP_MARKER="e82f26911ea850cb18d487a9b577c394d14feb44c5131e868f81a05d2b67a504"
CLIA_GROUP_MANIFEST="07c1fb926cfe34f94407e2f7fa35a0a520114b0472f683e931fedf87bed98dcb"
CLIA_GROUP_BASE_ASSETS={**HOSPITAL_NOTICE_BASE_ASSETS,**HOSPITAL_NOTICE_ASSETS}
CLIA_GROUP_ASSETS={"product/index.html":"1fa74d1c4ed44c5ce95871d41d4727c529b860d7d75be583fd1c9ce93e3b5455",
                   "product/product.js":"c8ad066864a248806a5b88858ecd8a5743b542b5f7fa24bf78f9cfa0c83be806"}
CLIA_GROUP_TEST_BLOB="e927f7bef78509442bad8af47333d4d7ca7ddf72"

# The #659 registry round-trip profile is based only on the accepted #658 hosted seal.
CLIA_ROUND_BASE="aab0f854eedb54b3f057d831d7ec05bcc45b3117"
CLIA_ROUND_RUN="48736162187"
CLIA_ROUND_MARKER="dea412f8b030a68df0f2b9a781c022e654bf70ccb91ee16f650dcbad66e42cf9"
CLIA_ROUND_MANIFEST="22c18e98b45de56eef1965c430295224f7319d74dab080ee4b90dc2fb7d85456"
CLIA_ROUND_BASE_ASSETS={**CLIA_GROUP_BASE_ASSETS,**CLIA_GROUP_ASSETS}
CLIA_ROUND_ASSETS={"product/index.html":"c81d4061778321f7818fb5c23f5d0ca096f0ab55392e911102888d813b429322",
                   "product/product.js":"3a245a7b24c9624be8c2c078f5b1a6627891aaf9b703e3e4c488ecbf533519a8"}
CLIA_ROUND_TEST_BLOB="a978305f4aff2f1347afedd869a29c73b934ecd6"

# The #660 notice bridge profile uses only the independently accepted #659 hosted seal.
CLIA_NOTICE_BASE="cd841de3123cfd955908effa0c090ae9d77fb79e"
CLIA_NOTICE_RUN="48755298125"
CLIA_NOTICE_MARKER="a8e474ee76355d91ef9a87dcc00be884f9a3450d074e92d6672048fe54cb4d60"
CLIA_NOTICE_MANIFEST="175904c918a0301b041b5ada30611bade31820e66c5f958991720d7e3977f373"
CLIA_NOTICE_TAR="21b644bb60863f6f69f49bf684db3599b3495c23ba2c42b032cbdf9517f299b9"
CLIA_NOTICE_SIZE=715796480
CLIA_NOTICE_PAYLOAD=712879601
CLIA_NOTICE_BASE_ASSETS={**CLIA_ROUND_BASE_ASSETS,**CLIA_ROUND_ASSETS}
CLIA_NOTICE_ASSETS={"product/index.html":"e04172f3f9b0206080079e3928cf8f49077f7d88f77598cc0b3bd5a67f971946",
                    "product/product.js":"76aebe1832fbf85549af70e276df4b4760252c042943f0d10d03e5d514fe988a"}
CLIA_NOTICE_TEST_BLOB="e29b7551d8322c9f94585d09798cdb53f019868b"

# #661 uses only hosted-and-accepted #660; no private workspace styling is overlaid.
CLIA_CHRON_BASE="581e1d14a7d61e241e856afd175877c33e4afe79"
CLIA_CHRON_RUN="48772782178"
CLIA_CHRON_MARKER="29f3dfe2d548e1672b0c8c63b9801c8ab4736ef458ead4872b9958baeca65059"
CLIA_CHRON_MANIFEST="4a08a9e1cb0c063a41db529756c749ced85df9f94aeec629c88c9caf94df383f"
CLIA_CHRON_TAR="7043b20bc5276b4e9bbe3fd8c88fe7b380d748b50eb661ba9fe580ae6cd45c60"
CLIA_CHRON_SIZE=715806720
CLIA_CHRON_PAYLOAD=712884520
CLIA_CHRON_BASE_ASSETS={**CLIA_NOTICE_BASE_ASSETS,**CLIA_NOTICE_ASSETS}
CLIA_CHRON_ASSETS={"product/index.html":"156b67fc1492dd063cf3d6d654b25e721b58ddedd012422d2a6a261a6c6ecc5d",
                   "product/product.js":"27128bc188dbffe22b795159462d829c5fe6b4bdcbe4b4a3ad7c8a435bf6c192",
                   "product/client.css":"be6f9d69d30b2964eeec32eab18b8c7d682ab0f323e60596331d1ac22a0414e1"}
CLIA_CHRON_TEST_BLOB="c2a232028dd036b24b4300270799a8ac1f1a580f"


# #662 overlays exactly the two customer-facing assets on accepted #663.
HOME_COMBINED_BASE="42ff994dfafaf8124bf28b793b9961b78e89c6a9"
HOME_COMBINED_RUN="48801856724"
HOME_COMBINED_MARKER="d4c7afe92e3ceadc99e108029e76b026fa2646cb3d4adc75f61ca8946e5dea52"
HOME_COMBINED_MANIFEST="7d47a3a860a6296e373c6063f60f8058d821b77834e6ea809fd1af0715d4194b"
HOME_COMBINED_TAR="85a9ae5f4410045845dca5c561c0876ac4500e9840a17fbd0e45abc896c7a9f2"
HOME_COMBINED_SIZE=715806720
HOME_COMBINED_PAYLOAD=712888525
HOME_COMBINED_BASE_ASSETS={**CLIA_CHRON_BASE_ASSETS,**CLIA_CHRON_ASSETS}
HOME_COMBINED_ASSETS={"product/index.html":"166222fbfa26b28b06911728a103753be737ba881d31bf045a060f98488caadd",
                      "product/product.js":"f378eb72472e756c1a46b014e9a09ce2891aa222adbc30b5d2d6cbf7aec58a1b"}
HOME_COMBINED_TEST_BLOB="f33199c0a2322be106c29c156c8df5ec1910d26d"

# #664 overlays exactly the two public product assets on accepted #662.
PORTABLE_BASE="bab46be821d7afb13548247897b232ced6827d05"
PORTABLE_RUN="48824542167"
PORTABLE_MARKER="ef4edd307393ebd1c70c8730f28d637c571f47ba68ce80bf8b3339f3a133faaa"
PORTABLE_MANIFEST="492bcedc82145d859896c199218153e9a8b08938386be2e5afc3cb86351fdd7a"
PORTABLE_TAR="bff2a78f105408e47839a3fecbb61a14718eb9295c48736497ea06b1a11d008b"
PORTABLE_SIZE=715816960
PORTABLE_PAYLOAD=712891280
PORTABLE_BASE_ASSETS={**HOME_COMBINED_BASE_ASSETS,**HOME_COMBINED_ASSETS}
PORTABLE_ASSETS={"product/index.html":"95d9230b4ec234f99bb0cabc7d23dd2a0ad4aa1582073bedd344907284058556",
                 "product/product.js":"fd0419a37c7da1584a37c4f723e81021141b037a6bd9df6e37bec0f61468ced5"}
PORTABLE_TEST_BLOB="903cbf5c24fc75a42d738d4556f488b0103c6317"

# Exact #664 accepted seal; financial qualification only, no projection staged.
SNF_INACTIVE_BASE="b9e1fc1e1ce61801f17653338aaf8c2e77ea3878"
SNF_INACTIVE_RUN="48843373315"
SNF_INACTIVE_MARKER="373984aeac86fd35d473bb73e7664662f567d8674298444c210ca05e0ea4c74c"
SNF_INACTIVE_MANIFEST="cd2f9c0689257b8dd49b7acd3df9275b8a6c1be85059cec4746c4e54ff4491d6"
SNF_INACTIVE_TAR="53f08051048073c8c8d62983c571923b643ad5c0f00bb68e00b9cf886e0036db"
SNF_INACTIVE_SIZE=715816960
SNF_INACTIVE_PAYLOAD=712894464
SNF_INACTIVE_BASE_ASSETS={**PORTABLE_BASE_ASSETS,**PORTABLE_ASSETS}
SNF_INACTIVE_ASSETS={"product/index.html":"363580be5e96b17c4959964c46be533df5775c34b219f593c10a69564c83fd52",
                     "product/product.js":"4cc5719816d3b8eecaa5c1130d698eed991a5f39295669c617d0e13dda057999"}
SNF_INACTIVE_TEST_BLOB=PORTABLE_TEST_BLOB


# #676 coordinated release (#665–676): exact public production seal; no private runtime or financial projection.
ASC_EVENT_ORACLE_BLOB="d7a6624ac503295916d7c3a9b5c922c589951f9b"
ICF_REDUCED_ORACLE_BLOB="fee3e48f23cd007548c8ba4210546ac0b81186f7"
DIALYSIS_DOSSIER_ORACLE_BLOB="cce5a0d715c7aec564dbc13e39b4f8ce4eeb2813"
CMP_REFERENCE_ORACLE_BLOB="d23e08da606efa04a963eb08df442dc58a6df91d"
COMMERCIAL_COVERAGE_ORACLE_BLOB="e648a4086cdc27075ca22eb5a12e1f3c0bc3f39b"
DOSSIER_SKIP_BASE="b03ec1736483eaea2c461ffabc594d0fa2b35d0b"
DOSSIER_SKIP_RUN="48865416757"
DOSSIER_SKIP_MARKER="baf250ae8e5607ed2b240c1d4775e61d56ba2bfb20f7efce1aa9cbec49e48cf9"
DOSSIER_SKIP_MANIFEST="aec107973371f2732d2db497b0da296bf39fa7620e1b9285d4d64044c3672b7e"
DOSSIER_SKIP_TAR="5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c"
DOSSIER_SKIP_SIZE=715816960
DOSSIER_SKIP_PAYLOAD=712900203
DOSSIER_SKIP_BASE_ASSETS={
    "product/index.html":"363580be5e96b17c4959964c46be533df5775c34b219f593c10a69564c83fd52",
    "product/product.js":"4cc5719816d3b8eecaa5c1130d698eed991a5f39295669c617d0e13dda057999",
    "product/product.css":"aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512",
    "product/client.css":"be6f9d69d30b2964eeec32eab18b8c7d682ab0f323e60596331d1ac22a0414e1",
}
DOSSIER_SKIP_ASSETS={
    "product/index.html":"ff815b54a29aab88a424c3673a5c71f6aa1c593465e665b91994ad174a2bd98c",
    "product/product.js":"be6e325f3e883949a500b371e6269880f01f036d4ac732347fc48df953c131a2",
    "product/client.css":"bdac91da2e1457f36ea904a0eac0b5496e556c9a09c8a2d9d1cb7e5245a50b40",
}
DOSSIER_SKIP_TEST_BLOB="fc82212cce60495a3531c0be6616432280bd839a"

# #677 qualifies the new application on the exact #676 public runtime.
# The public PUF is deliberately absent until main-only delivery and full retest.
SNF_PUBLIC_BASE="4171e743cd98df2bf9d29e1d96a4cc89995cd0bb"
SNF_PUBLIC_RUN="49287116767"
SNF_PUBLIC_TAR="2de7d3107fde24afccab4ba125cfe94c75278cca250ef63c017ee913a5777a0f"
SNF_PUBLIC_MARKER="e622c14060f63d051e47e5df35a4fd0ab696b4667efeb418ea999a80ab6231fc"
SNF_PUBLIC_MANIFEST="d3745d1f6bf0080c6fe40beedd6d8495d97a348bd18b2af38cc5da6a2b7bb29d"
SNF_PUBLIC_SIZE=715868160
SNF_PUBLIC_PAYLOAD=712942423
SNF_PUBLIC_BASE_ASSETS={**DOSSIER_SKIP_BASE_ASSETS,**DOSSIER_SKIP_ASSETS}
SNF_PUBLIC_ASSETS={
    "product/index.html": "4db52cfcc0413d3201e396ad88f0bee8b345e57cd5c543f8c41fadf6cc4acd79",
    "product/product.js": "15847e80558b6ccf19aa17170bbad8f0b087d6e8e80ad3b145bd07a97cffd029"
}
SNF_PUBLIC_TEST_BLOB="d4bb9e8e81faca835ea1b1178ed9a87f1963a956"

# Apply the infrastructure search to the exact #677 public runtime.
SERVICES_BASE="dee5c117ad4c8c0654252ff8f998e9355097e7e3"
SERVICES_RUN="49298841751"
SERVICES_TAR="a26f5d9affec5c3665d0749d0be58af00b6f745d7580bec53cc3ab8bdbf5358b"
SERVICES_MARKER="057a1cf1db3820406690ce384b278c3d4c8dcd38013ba8e31527bbd85403d393"
SERVICES_MANIFEST="8f41cb32ca61e2247d74a8553b0a58382e9dc6e64cdf318863b08c1665785dd9"
SERVICES_SIZE=717670400
SERVICES_PAYLOAD=714751336
SERVICES_BASE_ASSETS={**SNF_PUBLIC_BASE_ASSETS,**SNF_PUBLIC_ASSETS}
SERVICES_ASSETS={
    "product/index.html": "db63121840134031ee19ba79e3278a1c210072126a38fa92978c1e2bb5f5accf",
    "product/product.js": "45ff9df90d71aca6a69e5bfd8580a2e2f88056a2dac891dec12534db91af3fcc"
}
SERVICES_TEST_BLOB="bfd38351ea7d5b45bab25d0563936d4c2df9b599"
SERVICES_ORACLE_SHA="6d7b947a3131302fcc3895912e8274341bbfdf6878b9dc8b4097a318cb6d0227"

# #678 recovery image includes the financial projection. Role counts are added only
# by the protected preparation job after the separate public decision is checked.
REVIEW_BASE="eee04f860db5bf385b8f6dc904c9cea84d56ae26"
REVIEW_RUN="49323793967"
REVIEW_TAR="3a2e6046b46987ffb07a0b2a1b1c9a653bcc0cf1c7fc425f95ac0790840fe651"
REVIEW_MARKER="53194f246f08d4f72e32ab6829668c1813bff733a13dca7c851f91f541641ac2"
REVIEW_MANIFEST="89d99d059b7440369fadfbba8c0bc72ba001e1de5b374c11ad2b8cf6ee6ef328"
REVIEW_SIZE=717690880
REVIEW_PAYLOAD=714763583
REVIEW_BASE_ASSETS={**SERVICES_BASE_ASSETS,**SERVICES_ASSETS}
REVIEW_ASSETS={
    "product/index.html": "ebe6b4e8a627fb0236211aab38fac80aa8dbb597a4fd5631dfa19d67246456c3",
    "product/product.js": "79f834abbd8ca8a2ab317d193c456607e4e15b862d698f0819e85ba7ef67d2f0"
}
REVIEW_TEST_BLOB="d3f2b763aa6775ff7b5b4f071a631d34559ecc69"
SURVEY_REVIEW_PIN="beb0dbaba429a376b9bd4d58fd258818af6801dc775c2bae4b8e4f2b752a1cd0"
REVIEW_BROWSER_PIN="0bda60db3ab9824a19b302a186c5330677639ee35d0e6eeef29a7379bf2937ee"

def unpack(archive, root, nursing_date_links=False, nursing_same_tag=False, nursing_comparison=False, nursing_severity=False, nursing_bookmarks=False, hospital_timeline=False, nursing_chronology=False, organization_dates=False, saved_nursing_dates=False, regulatory_handoff=False, hospital_evidence_brief=False, hospital_survey_keys=False, hospital_hpt_brief=False, public_notice_row=False, hha_exact_survey=False, hospice_exact_survey=False, cah_exact_survey=False, opo_exact_survey=False, opo_bookmarks=False, saved_survey_comparison=False, home_survey_registry=False, saved_notice_review=False, home_care_brief=False, hospital_notice=False, clia_exact_group=False, clia_registry_round_trip=False, clia_notice_bridge=False, clia_registry_notice_chronology=False, home_care_combined=False, portable=False, snf_financial_inactive=False, dossier_skip=False, snf_public=False, systems=False, review=False):
    # Independently measured exact retained artifact; candidate selects only one named baseline.
    size=715714560 if regulatory_handoff else 715704320 if saved_nursing_dates else 715694080 if organization_dates else 715683840 if nursing_chronology or nursing_bookmarks or hospital_timeline else 715673600 if nursing_date_links or nursing_same_tag or nursing_comparison or nursing_severity else 715622400
    payload=712788058 if regulatory_handoff else 712780291 if saved_nursing_dates else 712773992 if organization_dates else 712767119 if nursing_chronology else 712764806 if hospital_timeline else 712758079 if nursing_bookmarks else 712756806 if nursing_severity else 712753030 if nursing_comparison else 712749962 if nursing_same_tag else 712748260 if nursing_date_links else 712699976
    tar_pin="46b0a3c9ece1e9c95089572f427089b5cd230e910616932c9e8c2bbb5d35f183" if regulatory_handoff else "5ea3d2c7bc7437079d56478ed19fe14c1fa50d6ff70dcb7af83eb7edb66381e1" if saved_nursing_dates else "fd440b063ff994cb03abe9c988a163fa53c094f84bdf3f9876b4bd31cb9dd770" if organization_dates else "815a9f6fda9b2f749251a920de799ec9655f805f145c148c4017190355ff49ab" if nursing_chronology else "ad93e1c4d5492b194174e2fbd55831f46b6946835899c819b9e3bdcf0a9f400a" if hospital_timeline else "bf966763da54d18248c7548a2cc18c836311422a9f65ec07be61f50578c12a47" if nursing_bookmarks else "dbbd20eea420d4f3bdc8409d28fefd9c0bb6c73a07f9b321a2e6db74887249c8" if nursing_severity else "2bfd3307f8796ed5bef9cfb89a190e4b52968ca6c121e7ce032f047d4bb253c1" if nursing_comparison else "88d31648e3f9ea0a0a307ca2356bec844fcc115054fbc3e8387575d5496eb74b" if nursing_same_tag else "4aa58c560f86655b122a384a48a39097d9b82a6b336672ed9c127d6a4bcd793d" if nursing_date_links else "a58383b66ca927ef4f87e62680c6c681330782444562862f16a80d34fd0a898a"
    marker_pin=REGULATORY_HANDOFF_MARKER if regulatory_handoff else SAVED_NURSING_DATES_MARKER if saved_nursing_dates else ORGANIZATION_DATES_MARKER if organization_dates else NURSING_CHRONOLOGY_MARKER if nursing_chronology else HOSPITAL_TIMELINE_MARKER if hospital_timeline else NURSING_BOOKMARKS_MARKER if nursing_bookmarks else NURSING_SEVERITY_MARKER if nursing_severity else NURSING_COMPARISON_MARKER if nursing_comparison else NURSING_SAME_TAG_MARKER if nursing_same_tag else NURSING_DATE_LINKS_BASE_MARKER if nursing_date_links else MARKER
    deployed=REGULATORY_HANDOFF_BASE if regulatory_handoff else SAVED_NURSING_DATES_BASE if saved_nursing_dates else ORGANIZATION_DATES_BASE if organization_dates else NURSING_CHRONOLOGY_BASE if nursing_chronology else HOSPITAL_TIMELINE_BASE if hospital_timeline else NURSING_BOOKMARKS_BASE if nursing_bookmarks else NURSING_SEVERITY_BASE if nursing_severity else NURSING_COMPARISON_BASE if nursing_comparison else NURSING_SAME_TAG_BASE if nursing_same_tag else NURSING_DATE_LINKS_BASE if nursing_date_links else DEPLOYED
    run="48318935617" if regulatory_handoff else "48290641022" if saved_nursing_dates else "48275062850" if organization_dates else "48255968966" if nursing_chronology else "48247273624" if hospital_timeline else "48239402000" if nursing_bookmarks else "48231646256" if nursing_severity else "48216402575" if nursing_comparison else "48199685162" if nursing_same_tag else "48191693349" if nursing_date_links else "47377165884"
    if hospital_evidence_brief:
        size,payload=715735040,712809601
        tar_pin="8478428a18c7216525b50d638d5ebe6b85660e7425263e88ed8e4801388ee2e7"
        marker_pin=HOSPITAL_EVIDENCE_BRIEF_MARKER
        deployed,run=HOSPITAL_EVIDENCE_BRIEF_BASE,"48444003631"
    if hospital_survey_keys:
        size,payload=715735040,712812750
        tar_pin="6b992df1aaeea19c20756ac28ec2dcf8cad068e497ad2eb44094f10a86a92132"
        marker_pin=HOSPITAL_SURVEY_KEYS_MARKER
        deployed,run=HOSPITAL_SURVEY_KEYS_BASE,"48452523849"
    if hospital_hpt_brief:
        size,payload=715735040,712816505
        tar_pin="ee3c5721bf1219d85b264098bd400b9cacb42f47a1a594e95653d82be5c3756a"
        marker_pin=HOSPITAL_HPT_BRIEF_MARKER
        deployed,run=HOSPITAL_HPT_BRIEF_BASE,"48467745369"
    if public_notice_row:
        size,payload=715745280,712819697
        tar_pin="70cc2ee096894361bfc62a737422f65b8f31d7ce921190ee7b75e445e635550f"
        marker_pin=PUBLIC_NOTICE_ROW_MARKER
        deployed,run=PUBLIC_NOTICE_ROW_BASE,"48487005234"

    if hha_exact_survey:
        size,payload=715745280,712820939
        tar_pin="fa5e9a15ff5efaa752bc160a1327102850603b8ebd5e380cd1fb20ae82ff5479"
        marker_pin=HHA_EXACT_SURVEY_MARKER
        deployed,run=HHA_EXACT_SURVEY_BASE,"48504461765"

    if hospice_exact_survey:
        size,payload=715745280,712824260
        tar_pin="7f27c3aaed986021e2c39ea4be4dcdc75d8cf10322061d15c369b3ca547d5ed3"
        marker_pin=HOSPICE_EXACT_SURVEY_MARKER
        deployed,run=HOSPICE_EXACT_SURVEY_BASE,"48524981192"

    if cah_exact_survey:
        size,payload=715745280,712828152
        tar_pin="3f5eaefacf6e7381baeede86fe86a8c21ab884f70736d4bf112839ce2c444c54"
        marker_pin=CAH_EXACT_SURVEY_MARKER
        deployed,run=CAH_EXACT_SURVEY_BASE,"48540657349"
    if opo_exact_survey:
        size,payload=715755520,712831380
        tar_pin="a68f1ddc797ed33349811ea410d45aac821b9fb071be6445568bc2581f163c83"
        marker_pin=OPO_EXACT_SURVEY_MARKER
        deployed,run=OPO_EXACT_SURVEY_BASE,OPO_EXACT_SURVEY_RUN
    if opo_bookmarks:
        size,payload=715755520,712834497
        tar_pin="ace29a8fcb2bda348ceca7bad8c5f62e0ae6fb63e58aa2ce7a2a8feceb37cef1"
        marker_pin=OPO_BOOKMARKS_MARKER
        deployed,run=OPO_BOOKMARKS_BASE,OPO_BOOKMARKS_RUN
    if saved_survey_comparison:
        size,payload=715765760,712839955
        tar_pin="f1822de02c42f1121f2acc947450c7db6487a7a262930861005d055755bd1cf2"
        marker_pin=SAVED_SURVEY_MARKER
        deployed,run=SAVED_SURVEY_BASE,SAVED_SURVEY_RUN
    if home_survey_registry:
        size,payload=715765760,712846693
        tar_pin="782067fa45cb7dcfb756bf21c10abca0f098d6767251dc678bdcaeb913968dc1"
        marker_pin=HOME_SURVEY_REGISTRY_MARKER
        deployed,run=HOME_SURVEY_REGISTRY_BASE,HOME_SURVEY_REGISTRY_RUN
    if saved_notice_review:
        size,payload=715776000,712851234
        tar_pin="00cd0050df7236dcb8ec6d34c52fa4bd4884d31bc1a393697f6db0fd9e32781a"
        marker_pin=SAVED_NOTICE_REVIEW_MARKER
        deployed,run=SAVED_NOTICE_REVIEW_BASE,SAVED_NOTICE_REVIEW_RUN
    if home_care_brief:
        size,payload=715776000,712858891
        tar_pin="b09ecfbd4eed40b762d290eb89fd603b234867d9f141efd4f76fde5d2810f6b8"
        marker_pin=HOME_CARE_BRIEF_MARKER
        deployed,run=HOME_CARE_BRIEF_BASE,HOME_CARE_BRIEF_RUN
    if hospital_notice:
        size,payload=715786240,712868826
        tar_pin="44421957f8a3acea984fde3121de25991dd68c73308555934abe2ba5357ec2f3"
        marker_pin=HOSPITAL_NOTICE_MARKER
        deployed,run=HOSPITAL_NOTICE_BASE,HOSPITAL_NOTICE_RUN
    if clia_exact_group:
        size,payload=715796480,712872793
        tar_pin="1cb8276f45b41aee5a24f68a085e2c0c4cc4704bebc6d6c0189c6b96e21273ce"
        marker_pin=CLIA_GROUP_MARKER
        deployed,run=CLIA_GROUP_BASE,CLIA_GROUP_RUN
    if clia_registry_round_trip:
        size,payload=715796480,712875551
        tar_pin="56db984a6a959a8ef646fd59782750aa19c49d2ecb17a8244807ca680ed3480b"
        marker_pin=CLIA_ROUND_MARKER
        deployed,run=CLIA_ROUND_BASE,CLIA_ROUND_RUN
    if clia_notice_bridge:
        size,payload=CLIA_NOTICE_SIZE,CLIA_NOTICE_PAYLOAD
        tar_pin=CLIA_NOTICE_TAR
        marker_pin=CLIA_NOTICE_MARKER
        deployed,run=CLIA_NOTICE_BASE,CLIA_NOTICE_RUN
    if clia_registry_notice_chronology:
        size,payload=CLIA_CHRON_SIZE,CLIA_CHRON_PAYLOAD
        tar_pin,marker_pin=CLIA_CHRON_TAR,CLIA_CHRON_MARKER
        deployed,run=CLIA_CHRON_BASE,CLIA_CHRON_RUN
    if home_care_combined:
        size,payload=HOME_COMBINED_SIZE,HOME_COMBINED_PAYLOAD
        tar_pin,marker_pin=HOME_COMBINED_TAR,HOME_COMBINED_MARKER
        deployed,run=HOME_COMBINED_BASE,HOME_COMBINED_RUN
    if portable:
        size,payload=PORTABLE_SIZE,PORTABLE_PAYLOAD
        tar_pin,marker_pin=PORTABLE_TAR,PORTABLE_MARKER
        deployed,run=PORTABLE_BASE,PORTABLE_RUN
    if snf_financial_inactive:
        size,payload=SNF_INACTIVE_SIZE,SNF_INACTIVE_PAYLOAD
        tar_pin,marker_pin=SNF_INACTIVE_TAR,SNF_INACTIVE_MARKER
        deployed,run=SNF_INACTIVE_BASE,SNF_INACTIVE_RUN
    if dossier_skip:
        size,payload=DOSSIER_SKIP_SIZE,DOSSIER_SKIP_PAYLOAD
        tar_pin,marker_pin=DOSSIER_SKIP_TAR,DOSSIER_SKIP_MARKER
        deployed,run=DOSSIER_SKIP_BASE,DOSSIER_SKIP_RUN
    if snf_public:
        size,payload=SNF_PUBLIC_SIZE,SNF_PUBLIC_PAYLOAD
        tar_pin,marker_pin=SNF_PUBLIC_TAR,SNF_PUBLIC_MARKER
        deployed,run=SNF_PUBLIC_BASE,SNF_PUBLIC_RUN
    if review:
        require(systems, "review needs the full systems profile")
        size,payload=REVIEW_SIZE,REVIEW_PAYLOAD
        tar_pin,marker_pin=REVIEW_TAR,REVIEW_MARKER
        deployed,run=REVIEW_BASE,REVIEW_RUN
    elif systems:
        size,payload=SERVICES_SIZE,SERVICES_PAYLOAD
        tar_pin,marker_pin=SERVICES_TAR,SERVICES_MARKER
        deployed,run=SERVICES_BASE,SERVICES_RUN
    require(archive.stat().st_size == size, "exact sealed tar size")
    h = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    require(h.hexdigest() == tar_pin,
            "exact sealed tar checksum")
    with tarfile.open(archive) as t:
        members = t.getmembers()
        require(len(members) == (3820 if systems else 3818) and sum(m.isfile() for m in members) == (3763 if systems else 3762)
                and sum(m.isdir() for m in members) == (57 if systems else 56)
                and sum(m.size for m in members) == payload,
                "exact sealed archive inventory")
        require(all((m.isfile() or m.isdir()) and not m.name.startswith("/") and
                    ".." not in Path(m.name).parts for m in members), "sealed archive paths")
        t.extractall(root, filter="data")
    marker = (root/"regulatory-delivery.json").read_bytes()
    require(digest(marker) == marker_pin, "exact deployed marker")
    d = json.loads(marker)
    require(d["source_commit"] == deployed and d["workflow_run"] == run
            and d["source_observations"] == 4526547, "exact deployed scope")
    if systems:
        projection=root/"web/cms-snf-fy2024/contract-personnel.json"
        require(d["runtime_manifest_sha256"]==(REVIEW_MANIFEST if review else SERVICES_MANIFEST) and
                digest(projection.read_bytes())==d["snf_puf"]["projection_sha256"]==
                "ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016",
                "exact accepted public runtime and financial projection")
        require(not any((root/k).exists() for k in ("web/hcris-financial","product/hcris-financial")),
                "private financial paths must remain absent")
    elif snf_public:
        require(d["runtime_manifest_sha256"]==SNF_PUBLIC_MANIFEST,"exact accepted #676 runtime manifest")
        require(not any((root/k).exists() for k in ("web/hcris-financial","product/hcris-financial","web/cms-snf-fy2024")),
                "pre-admission base must not contain any nursing financial projection")
    elif dossier_skip:
        require(d["runtime_manifest_sha256"]==DOSSIER_SKIP_MANIFEST,"exact dossier-skip public runtime manifest")
        require(not (root/"web/hcris-financial").exists(),"no private financial payload in public dossier seal")
    elif snf_financial_inactive:
        require(d["runtime_manifest_sha256"]==SNF_INACTIVE_MANIFEST,"exact accepted #664 runtime manifest")
        require(not (root/"web/hcris-financial").exists(),"no private financial payload in public seal")
    elif portable:
        require(d["runtime_manifest_sha256"]==PORTABLE_MANIFEST,"exact accepted #662 runtime manifest")
    elif home_care_combined:
        require(d["runtime_manifest_sha256"]==HOME_COMBINED_MANIFEST,"exact accepted #663 runtime manifest")
    elif clia_registry_notice_chronology:
        require(d["runtime_manifest_sha256"]==CLIA_CHRON_MANIFEST,"exact accepted #660 runtime manifest")
    elif clia_notice_bridge:
        require(d["runtime_manifest_sha256"]==CLIA_NOTICE_MANIFEST,"exact accepted #659 runtime manifest")
    elif clia_registry_round_trip:
        require(d["runtime_manifest_sha256"]==CLIA_ROUND_MANIFEST,"exact #658 runtime manifest")
    elif clia_exact_group:
        require(d["runtime_manifest_sha256"]==CLIA_GROUP_MANIFEST,"exact #656 runtime manifest")
    elif hospital_notice:
        require(d["runtime_manifest_sha256"]==HOSPITAL_NOTICE_MANIFEST,"exact corrected #655 runtime manifest")
    elif home_care_brief:
        require(d["runtime_manifest_sha256"]==HOME_CARE_BRIEF_MANIFEST,"exact #654 runtime manifest")
    elif saved_notice_review:
        require(d["runtime_manifest_sha256"]==SAVED_NOTICE_REVIEW_MANIFEST,"exact #653 runtime manifest")
    elif home_survey_registry:
        require(d["runtime_manifest_sha256"]==HOME_SURVEY_REGISTRY_MANIFEST,"exact #652 runtime manifest")
    elif saved_survey_comparison:
        require(d["runtime_manifest_sha256"]==SAVED_SURVEY_MANIFEST,"exact #651 runtime manifest")
    elif opo_bookmarks:
        require(d["runtime_manifest_sha256"]==OPO_BOOKMARKS_MANIFEST,"exact #649 runtime manifest")
    elif opo_exact_survey:
        require(d["runtime_manifest_sha256"]==OPO_EXACT_SURVEY_MANIFEST,"exact #648 runtime manifest")
    elif cah_exact_survey:
        require(d["runtime_manifest_sha256"]==CAH_EXACT_SURVEY_MANIFEST,"exact #647 runtime manifest")
    elif hospice_exact_survey:
        require(d["runtime_manifest_sha256"]==HOSPICE_EXACT_SURVEY_MANIFEST,"exact #645 runtime manifest")
    elif hha_exact_survey:
        require(d["runtime_manifest_sha256"]==HHA_EXACT_SURVEY_MANIFEST,"exact #643 runtime manifest")
    elif public_notice_row:
        require(d["runtime_manifest_sha256"]==PUBLIC_NOTICE_ROW_MANIFEST,"exact #642 runtime manifest")
    elif hospital_hpt_brief:
        require(d["runtime_manifest_sha256"]==HOSPITAL_HPT_BRIEF_MANIFEST,"exact #640 runtime manifest")
    elif hospital_survey_keys:
        require(d["runtime_manifest_sha256"]==HOSPITAL_SURVEY_KEYS_MANIFEST,"exact #639 runtime manifest")
    elif hospital_evidence_brief:
        require(d["runtime_manifest_sha256"]==HOSPITAL_EVIDENCE_BRIEF_MANIFEST,"exact #638 runtime manifest")
    elif regulatory_handoff:
        require(d["runtime_manifest_sha256"]==REGULATORY_HANDOFF_MANIFEST,"exact #633 runtime manifest")
    if saved_nursing_dates:
        require(d["runtime_manifest_sha256"]==SAVED_NURSING_DATES_MANIFEST,"exact #631 scoped-composite runtime manifest")
    if organization_dates:
        require(d["runtime_manifest_sha256"]==ORGANIZATION_DATES_MANIFEST,"exact organization dates base runtime manifest")
    if nursing_chronology:
        require(d["runtime_manifest_sha256"]==NURSING_CHRONOLOGY_MANIFEST,"exact chronology base runtime manifest")
    require(sum(p.is_file() for p in root.rglob("*")) == (3763 if systems else 3762), "sealed file population")



def inventory(root):
    return {str(p.relative_to(root)):{"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
            for p in sorted(root.rglob("*")) if p.is_file()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--observe-entry",action="store_true",help="Diagnostic only; do not execute or claim full gate")
    p.add_argument("--portfolio-enforcement",action="store_true",help="Use the exact independent portfolio-enforcement candidate pins")
    p.add_argument("--asc-bounded",action="store_true",help="Use the exact ASC bounded-readiness candidate pins")
    p.add_argument("--hha-pinned-retry",action="store_true",help="Use the exact HHA pinned retry candidate pins")
    p.add_argument("--nursing-date-default",action="store_true",help="Use exact nursing date-context candidate pins")
    p.add_argument("--nursing-date-links",action="store_true",help="Qualify exact nursing date links over deployed #621")
    p.add_argument("--nursing-same-tag",action="store_true",help="Use exact #623 production bundle for same-tag history")
    p.add_argument("--nursing-comparison",action="store_true",help="Use exact #624 production bundle for a two-record comparison")
    p.add_argument("--nursing-severity",action="store_true",help="Qualify exact CMS scope/severity context over deployed #625")
    p.add_argument("--nursing-bookmarks",action="store_true",help="Qualify exact local evidence bookmarks over deployed #627")
    p.add_argument("--hospital-timeline",action="store_true",help="Qualify the exact hospital timeline candidate over deployed #628")
    p.add_argument("--nursing-chronology",action="store_true",help="Qualify exact nursing chronology over deployed #629")
    p.add_argument("--organization-dates",action="store_true",help="Qualify exact organization member dates over deployed #630")
    p.add_argument("--saved-nursing-dates",action="store_true",help="Qualify saved nursing chronology comparison over exact #631 runtime")
    p.add_argument("--regulatory-handoff",action="store_true",help="Qualify regulatory search comparison over exact #633 runtime")
    p.add_argument("--nursing-brief",action="store_true",help="Qualify the exact nursing evidence brief plus #634 over the sealed #633 runtime")
    p.add_argument("--nursing-brief-cycle1",action="store_true",help="Qualify bounded fire summary and import guidance over the same exact sealed #633 runtime")
    p.add_argument("--combined-nursing-report",action="store_true",help="Qualify exact combined nursing evidence report over sealed #633 runtime")
    p.add_argument("--mixed-provider-report",action="store_true",help="Qualify exact combined hospital/nursing report over sealed #633 runtime")
    p.add_argument("--hospital-evidence-brief",action="store_true",help="Qualify the exact standalone hospital evidence brief over #638")
    p.add_argument("--hospital-survey-keys",action="store_true",help="Qualify exact hospital survey-key navigation over sealed #639 runtime")
    p.add_argument("--hospital-hpt-brief",action="store_true",help="Qualify exact hospital price transparency evidence over sealed #640 runtime")
    p.add_argument("--public-notice-row",action="store_true",help="Qualify exact CMS notice links against sealed #642 runtime")
    p.add_argument("--hha-exact-survey",action="store_true",help="Qualify exact HHA survey links on the sealed #643 artifact")
    p.add_argument("--hospice-exact-survey",action="store_true",help="Qualify exact Hospice survey links on the sealed #645 artifact")
    p.add_argument("--cah-exact-survey",action="store_true",help="Qualify exact CAH reported survey groups against the sealed #647 runtime")
    p.add_argument("--opo-exact-survey",action="store_true",help="Qualify exact OPO reported surveys against the sealed #648 runtime")
    p.add_argument("--opo-bookmarks",action="store_true",help="Qualify exact local OPO survey bookmarks over the sealed #649 runtime")
    p.add_argument("--saved-survey-comparison",action="store_true",help="Qualify exact cross-program historical surveys over the sealed #651 runtime")
    p.add_argument("--home-survey-registry",action="store_true",help="Qualify exact HHA/hospice survey and registry returns on sealed #652")
    p.add_argument("--saved-notice-review",action="store_true",help="Qualify exact saved-record notice review on the sealed #653 runtime")
    p.add_argument("--home-care-brief",action="store_true",help="Qualify the exact home-care dossier brief on the sealed #654 public runtime")
    p.add_argument("--hospital-notice",action="store_true",help="Qualify the exact hospital-notice report on the corrected #655 public runtime")
    p.add_argument("--clia-exact-group",action="store_true",help="Qualify exact CLIA survey groups on the sealed #656 public runtime")
    p.add_argument("--clia-registry-round-trip",action="store_true",help="Qualify exact CLIA registry round trip on the sealed #658 public runtime")
    p.add_argument("--clia-notice-bridge",action="store_true",help="Qualify exact CLIA notice-to-survey groups on the sealed #659 runtime")
    p.add_argument("--clia-registry-notice-chronology",action="store_true",help="Qualify exact CLIA notice history on the sealed accepted #660 runtime")
    p.add_argument("--snf-financial-inactive",action="store_true",help="Qualify financial code on exact #664 public runtime with no private projection")
    p.add_argument("--portable",action="store_true",help="Qualify the exact public shareable report over hosted #662")
    p.add_argument("--home-care-combined",action="store_true",help="Qualify the exact home-care combined report over hosted #663")
    p.add_argument("--dossier-skip",action="store_true",help="Qualify combined facility research, exact exports and keyboard navigation against the exact public seal")
    p.add_argument("--snf-public",action="store_true",help="Qualify the isolated financial application on the exact #676 public release")
    p.add_argument("--systems",action="store_true",help="Qualify nursing infrastructure research on #677")
    p.add_argument("--review",action="store_true",help="Qualify the fiscal review against #678")
    args=p.parse_args()
    require(sum((args.review,args.systems,args.snf_public,args.dossier_skip,args.snf_financial_inactive,args.portable,args.home_care_combined,args.clia_registry_notice_chronology,args.clia_notice_bridge,args.clia_registry_round_trip,args.clia_exact_group,args.hospital_notice,args.home_care_brief,args.saved_notice_review,args.home_survey_registry,args.saved_survey_comparison,args.opo_bookmarks,args.opo_exact_survey,args.cah_exact_survey,args.hospice_exact_survey,args.hha_exact_survey,args.public_notice_row,args.hospital_hpt_brief,args.hospital_survey_keys,args.hospital_evidence_brief,args.mixed_provider_report,args.combined_nursing_report,args.nursing_brief_cycle1,args.nursing_brief,args.regulatory_handoff,args.saved_nursing_dates,args.organization_dates,args.nursing_chronology,args.hospital_timeline,args.nursing_bookmarks,args.nursing_severity,args.nursing_comparison,args.nursing_same_tag,args.nursing_date_links,args.nursing_date_default,args.hha_pinned_retry,args.asc_bounded,args.portfolio_enforcement))<=1, "one exact candidate profile")
    if args.review:
        args.systems=True
    combined_suite=args.systems or args.snf_public or args.dossier_skip
    clia_notice_suite=combined_suite or args.clia_notice_bridge or args.clia_registry_notice_chronology or args.home_care_combined or args.portable or args.snf_financial_inactive
    clia_round_trip_suite=args.clia_registry_round_trip or clia_notice_suite
    clia_group_suite=args.clia_exact_group or clia_round_trip_suite
    hospital_notice_suite=args.hospital_notice or clia_group_suite
    survey_registry_group=args.home_survey_registry or args.saved_notice_review or args.home_care_brief or hospital_notice_suite
    opo_group=args.opo_exact_survey or args.opo_bookmarks or args.saved_survey_comparison or survey_registry_group
    hospital_brief_runtime=args.hospital_evidence_brief or args.hospital_survey_keys or args.hospital_hpt_brief or args.public_notice_row or args.hha_exact_survey or args.hospice_exact_survey or args.cah_exact_survey or opo_group
    brief_runtime=args.nursing_brief or args.nursing_brief_cycle1 or args.combined_nursing_report or args.mixed_provider_report or hospital_brief_runtime
    handoff_or_brief=args.regulatory_handoff or brief_runtime
    assets=REVIEW_ASSETS if args.review else SERVICES_ASSETS if args.systems else SNF_PUBLIC_ASSETS if args.snf_public else DOSSIER_SKIP_ASSETS if args.dossier_skip else SNF_INACTIVE_ASSETS if args.snf_financial_inactive else PORTABLE_ASSETS if args.portable else HOME_COMBINED_ASSETS if args.home_care_combined else CLIA_CHRON_ASSETS if args.clia_registry_notice_chronology else CLIA_NOTICE_ASSETS if args.clia_notice_bridge else CLIA_ROUND_ASSETS if args.clia_registry_round_trip else CLIA_GROUP_ASSETS if args.clia_exact_group else HOSPITAL_NOTICE_ASSETS if args.hospital_notice else HOME_CARE_BRIEF_ASSETS if args.home_care_brief else SAVED_NOTICE_REVIEW_ASSETS if args.saved_notice_review else HOME_SURVEY_REGISTRY_ASSETS if args.home_survey_registry else SAVED_SURVEY_ASSETS if args.saved_survey_comparison else OPO_BOOKMARKS_ASSETS if args.opo_bookmarks else OPO_EXACT_SURVEY_ASSETS if args.opo_exact_survey else CAH_EXACT_SURVEY_ASSETS if args.cah_exact_survey else HOSPICE_EXACT_SURVEY_ASSETS if args.hospice_exact_survey else HHA_EXACT_SURVEY_ASSETS if args.hha_exact_survey else PUBLIC_NOTICE_ROW_ASSETS if args.public_notice_row else HOSPITAL_HPT_BRIEF_ASSETS if args.hospital_hpt_brief else HOSPITAL_SURVEY_KEYS_ASSETS if args.hospital_survey_keys else HOSPITAL_EVIDENCE_BRIEF_ASSETS if args.hospital_evidence_brief else MIXED_PROVIDER_REPORT_ASSETS if args.mixed_provider_report else COMBINED_NURSING_REPORT_ASSETS if args.combined_nursing_report else NURSING_BRIEF_CYCLE1_ASSETS if args.nursing_brief_cycle1 else NURSING_BRIEF_ASSETS if args.nursing_brief else REGULATORY_HANDOFF_ASSETS if args.regulatory_handoff else SAVED_NURSING_DATES_ASSETS if args.saved_nursing_dates else ORGANIZATION_DATES_ASSETS if args.organization_dates else NURSING_CHRONOLOGY_ASSETS if args.nursing_chronology else HOSPITAL_TIMELINE_ASSETS if args.hospital_timeline else NURSING_BOOKMARKS_ASSETS if args.nursing_bookmarks else NURSING_SEVERITY_ASSETS if args.nursing_severity else NURSING_COMPARISON_ASSETS if args.nursing_comparison else NURSING_SAME_TAG_ASSETS if args.nursing_same_tag else NURSING_DATE_LINKS_ASSETS if args.nursing_date_links else NURSING_DATE_DEFAULT_ASSETS if args.nursing_date_default else HHA_RETRY_ASSETS if args.hha_pinned_retry else ASC_BOUNDED_ASSETS if args.asc_bounded else PORTFOLIO_ENFORCEMENT_ASSETS if args.portfolio_enforcement else CANDIDATE_ASSETS
    test_blob=REVIEW_TEST_BLOB if args.review else SERVICES_TEST_BLOB if args.systems else SNF_PUBLIC_TEST_BLOB if args.snf_public else DOSSIER_SKIP_TEST_BLOB if args.dossier_skip else SNF_INACTIVE_TEST_BLOB if args.snf_financial_inactive else PORTABLE_TEST_BLOB if args.portable else HOME_COMBINED_TEST_BLOB if args.home_care_combined else CLIA_CHRON_TEST_BLOB if args.clia_registry_notice_chronology else CLIA_NOTICE_TEST_BLOB if args.clia_notice_bridge else CLIA_ROUND_TEST_BLOB if args.clia_registry_round_trip else CLIA_GROUP_TEST_BLOB if args.clia_exact_group else HOSPITAL_NOTICE_TEST_BLOB if args.hospital_notice else SAVED_NOTICE_REVIEW_TEST_BLOB if args.saved_notice_review or args.home_care_brief else HOME_SURVEY_REGISTRY_TEST_BLOB if args.home_survey_registry else SAVED_SURVEY_TEST_BLOB if args.saved_survey_comparison else OPO_BOOKMARKS_TEST_BLOB if args.opo_bookmarks else OPO_EXACT_SURVEY_TEST_BLOB if args.opo_exact_survey else CAH_EXACT_SURVEY_TEST_BLOB if args.cah_exact_survey else HOSPICE_EXACT_SURVEY_TEST_BLOB if args.hospice_exact_survey else HHA_EXACT_SURVEY_TEST_BLOB if args.hha_exact_survey else PUBLIC_NOTICE_ROW_TEST_BLOB if args.public_notice_row else HOSPITAL_HPT_BRIEF_TEST_BLOB if args.hospital_hpt_brief else HOSPITAL_SURVEY_KEYS_TEST_BLOB if args.hospital_survey_keys else HOSPITAL_EVIDENCE_BRIEF_TEST_BLOB if args.hospital_evidence_brief else MIXED_PROVIDER_REPORT_TEST_BLOB if args.mixed_provider_report else COMBINED_NURSING_REPORT_TEST_BLOB if args.combined_nursing_report else NURSING_BRIEF_CYCLE1_TEST_BLOB if args.nursing_brief_cycle1 else NURSING_BRIEF_TEST_BLOB if args.nursing_brief else REGULATORY_HANDOFF_TEST_BLOB if args.regulatory_handoff else SAVED_NURSING_DATES_TEST_BLOB if args.saved_nursing_dates else ORGANIZATION_DATES_TEST_BLOB if args.organization_dates else NURSING_CHRONOLOGY_TEST_BLOB if args.nursing_chronology else HOSPITAL_TIMELINE_TEST_BLOB if args.hospital_timeline else NURSING_BOOKMARKS_TEST_BLOB if args.nursing_bookmarks else NURSING_SEVERITY_TEST_BLOB if args.nursing_severity else NURSING_COMPARISON_TEST_BLOB if args.nursing_comparison else NURSING_SAME_TAG_TEST_BLOB if args.nursing_same_tag else NURSING_DATE_LINKS_TEST_BLOB if args.nursing_date_links else NURSING_DATE_DEFAULT_TEST_BLOB if args.nursing_date_default else HHA_RETRY_TEST_BLOB if args.hha_pinned_retry else ASC_BOUNDED_TEST_BLOB if args.asc_bounded else PORTFOLIO_ENFORCEMENT_TEST_BLOB if args.portfolio_enforcement else TEST_BLOB
    with tempfile.TemporaryDirectory(prefix="portfolio-restored-runtime-") as td:
        root=Path(td)
        unpack(args.sealed,root,args.nursing_date_links,args.nursing_same_tag,args.nursing_comparison,args.nursing_severity,args.nursing_bookmarks,args.hospital_timeline,args.nursing_chronology,args.organization_dates,args.saved_nursing_dates,handoff_or_brief,args.hospital_evidence_brief,args.hospital_survey_keys,args.hospital_hpt_brief,args.public_notice_row,args.hha_exact_survey,args.hospice_exact_survey,args.cah_exact_survey,args.opo_exact_survey,args.opo_bookmarks,args.saved_survey_comparison,args.home_survey_registry,args.saved_notice_review,args.home_care_brief,args.hospital_notice,args.clia_exact_group,args.clia_registry_round_trip,args.clia_notice_bridge,args.clia_registry_notice_chronology,args.home_care_combined,args.portable,args.snf_financial_inactive,
               dossier_skip=args.dossier_skip,snf_public=args.snf_public,systems=args.systems,review=args.review)
        before=inventory(root)
        require(len(before)==(3763 if args.systems else 3762),"exact sealed inventory")
        require(all(before[k]["sha256"]==v for k,v in (REVIEW_BASE_ASSETS if args.review else SERVICES_BASE_ASSETS if args.systems else SNF_PUBLIC_BASE_ASSETS if args.snf_public else DOSSIER_SKIP_BASE_ASSETS if args.dossier_skip else SNF_INACTIVE_BASE_ASSETS if args.snf_financial_inactive else PORTABLE_BASE_ASSETS if args.portable else HOME_COMBINED_BASE_ASSETS if args.home_care_combined else CLIA_CHRON_BASE_ASSETS if args.clia_registry_notice_chronology else CLIA_NOTICE_BASE_ASSETS if args.clia_notice_bridge else CLIA_ROUND_BASE_ASSETS if args.clia_registry_round_trip else CLIA_GROUP_BASE_ASSETS if args.clia_exact_group else HOSPITAL_NOTICE_BASE_ASSETS if args.hospital_notice else HOME_CARE_BRIEF_BASE_ASSETS if args.home_care_brief else SAVED_NOTICE_REVIEW_BASE_ASSETS if args.saved_notice_review else HOME_SURVEY_REGISTRY_BASE_ASSETS if args.home_survey_registry else SAVED_SURVEY_BASE_ASSETS if args.saved_survey_comparison else OPO_BOOKMARKS_BASE_ASSETS if args.opo_bookmarks else OPO_EXACT_BASE_ASSETS if args.opo_exact_survey else CAH_EXACT_BASE_ASSETS if args.cah_exact_survey else HHA_EXACT_SURVEY_ASSETS if args.hospice_exact_survey else PUBLIC_NOTICE_ROW_ASSETS if args.hha_exact_survey else HOSPITAL_HPT_BRIEF_ASSETS if args.public_notice_row else HOSPITAL_SURVEY_KEYS_ASSETS if args.hospital_hpt_brief else HOSPITAL_EVIDENCE_BRIEF_ASSETS if args.hospital_survey_keys else MIXED_PROVIDER_REPORT_ASSETS if args.hospital_evidence_brief else {**NURSING_DATE_DEFAULT_ASSETS,**SAVED_NURSING_DATES_ASSETS} if handoff_or_brief else {**NURSING_DATE_DEFAULT_ASSETS,**ORGANIZATION_DATES_ASSETS} if args.saved_nursing_dates else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_CHRONOLOGY_ASSETS} if args.organization_dates else {**NURSING_DATE_DEFAULT_ASSETS,**HOSPITAL_TIMELINE_ASSETS} if args.nursing_chronology else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_BOOKMARKS_ASSETS} if args.hospital_timeline else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_SEVERITY_ASSETS} if args.nursing_bookmarks else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_COMPARISON_ASSETS} if args.nursing_severity else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_DATE_LINKS_ASSETS} if args.nursing_same_tag else {**NURSING_DATE_DEFAULT_ASSETS,**NURSING_DATE_LINKS_ASSETS,**NURSING_SAME_TAG_ASSETS} if args.nursing_comparison else NURSING_DATE_DEFAULT_ASSETS if args.nursing_date_links else BASE_ASSETS).items()),"exact deployed base assets")
        if args.dossier_skip:
            commercial_baseline_bytes=(root/"product/product.js").read_bytes()
        for name,pin in assets.items():
            raw=(ROOT/name).read_bytes()
            require(digest(raw)==pin,"exact qualified candidate asset")
            (root/name).write_bytes(raw)
        after=inventory(root)
        require(set(before)==set(after) and {k for k in before if before[k]!=after[k]}==set(assets),
                "only exact cumulative intended runtime changes")
        require(all((root/"web"/pack/"manifest.json").is_file()
                    for pack in ("cms-qcor-hospice","cms-qcor-hha-factual")),"full restored public packs")
        test=(ROOT/"scripts/test_greenfield_product.py").read_bytes()
        require(hashlib.sha1(("blob "+str(len(test))+"\0").encode()+test).hexdigest()==test_blob,
                "exact directory candidate test including retained 304 verification")
        scripts=root/"scripts"
        scripts.mkdir()
        (scripts/"test_greenfield_product.py").write_bytes(test)
        receipt={"status":"PREPARED","deployed_base_commit":REVIEW_BASE if args.review else SERVICES_BASE if args.systems else SNF_PUBLIC_BASE if args.snf_public else DOSSIER_SKIP_BASE if args.dossier_skip else SNF_INACTIVE_BASE if args.snf_financial_inactive else PORTABLE_BASE if args.portable else HOME_COMBINED_BASE if args.home_care_combined else CLIA_CHRON_BASE if args.clia_registry_notice_chronology else CLIA_NOTICE_BASE if args.clia_notice_bridge else CLIA_ROUND_BASE if args.clia_registry_round_trip else CLIA_GROUP_BASE if args.clia_exact_group else HOSPITAL_NOTICE_BASE if args.hospital_notice else HOME_CARE_BRIEF_BASE if args.home_care_brief else SAVED_NOTICE_REVIEW_BASE if args.saved_notice_review else HOME_SURVEY_REGISTRY_BASE if args.home_survey_registry else SAVED_SURVEY_BASE if args.saved_survey_comparison else OPO_BOOKMARKS_BASE if args.opo_bookmarks else OPO_EXACT_SURVEY_BASE if args.opo_exact_survey else CAH_EXACT_SURVEY_BASE if args.cah_exact_survey else HOSPICE_EXACT_SURVEY_BASE if args.hospice_exact_survey else HHA_EXACT_SURVEY_BASE if args.hha_exact_survey else PUBLIC_NOTICE_ROW_BASE if args.public_notice_row else HOSPITAL_HPT_BRIEF_BASE if args.hospital_hpt_brief else HOSPITAL_SURVEY_KEYS_BASE if args.hospital_survey_keys else HOSPITAL_EVIDENCE_BRIEF_BASE if args.hospital_evidence_brief else REGULATORY_HANDOFF_BASE if handoff_or_brief else SAVED_NURSING_DATES_BASE if args.saved_nursing_dates else ORGANIZATION_DATES_BASE if args.organization_dates else NURSING_CHRONOLOGY_BASE if args.nursing_chronology else HOSPITAL_TIMELINE_BASE if args.hospital_timeline else NURSING_BOOKMARKS_BASE if args.nursing_bookmarks else NURSING_SEVERITY_BASE if args.nursing_severity else NURSING_COMPARISON_BASE if args.nursing_comparison else NURSING_SAME_TAG_BASE if args.nursing_same_tag else NURSING_DATE_LINKS_BASE if args.nursing_date_links else DEPLOYED,
                 "base_marker_sha256":REVIEW_MARKER if args.review else SERVICES_MARKER if args.systems else SNF_PUBLIC_MARKER if args.snf_public else DOSSIER_SKIP_MARKER if args.dossier_skip else SNF_INACTIVE_MARKER if args.snf_financial_inactive else PORTABLE_MARKER if args.portable else HOME_COMBINED_MARKER if args.home_care_combined else CLIA_CHRON_MARKER if args.clia_registry_notice_chronology else CLIA_NOTICE_MARKER if args.clia_notice_bridge else CLIA_ROUND_MARKER if args.clia_registry_round_trip else CLIA_GROUP_MARKER if args.clia_exact_group else HOSPITAL_NOTICE_MARKER if args.hospital_notice else HOME_CARE_BRIEF_MARKER if args.home_care_brief else SAVED_NOTICE_REVIEW_MARKER if args.saved_notice_review else HOME_SURVEY_REGISTRY_MARKER if args.home_survey_registry else SAVED_SURVEY_MARKER if args.saved_survey_comparison else OPO_BOOKMARKS_MARKER if args.opo_bookmarks else OPO_EXACT_SURVEY_MARKER if args.opo_exact_survey else CAH_EXACT_SURVEY_MARKER if args.cah_exact_survey else HOSPICE_EXACT_SURVEY_MARKER if args.hospice_exact_survey else HHA_EXACT_SURVEY_MARKER if args.hha_exact_survey else PUBLIC_NOTICE_ROW_MARKER if args.public_notice_row else HOSPITAL_HPT_BRIEF_MARKER if args.hospital_hpt_brief else HOSPITAL_SURVEY_KEYS_MARKER if args.hospital_survey_keys else HOSPITAL_EVIDENCE_BRIEF_MARKER if args.hospital_evidence_brief else REGULATORY_HANDOFF_MARKER if handoff_or_brief else SAVED_NURSING_DATES_MARKER if args.saved_nursing_dates else ORGANIZATION_DATES_MARKER if args.organization_dates else NURSING_CHRONOLOGY_MARKER if args.nursing_chronology else HOSPITAL_TIMELINE_MARKER if args.hospital_timeline else NURSING_BOOKMARKS_MARKER if args.nursing_bookmarks else NURSING_SEVERITY_MARKER if args.nursing_severity else NURSING_COMPARISON_MARKER if args.nursing_comparison else NURSING_SAME_TAG_MARKER if args.nursing_same_tag else NURSING_DATE_LINKS_BASE_MARKER if args.nursing_date_links else MARKER,
                 "runtime_files":len(before),"unchanged_runtime_files":len(before)-len(assets),
                 "changed_runtime_paths":sorted(assets),"candidate_asset_sha256":assets,
                 "test_git_blob":test_blob,"test_sha256":digest(test),"public_runtime_packs":25,
                 "hha_hospice_present":True,"public_promotion":False}
        args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
        if args.observe_entry:
            diagnostic=args.receipt.with_name("portfolio-entry-observation.json")
            receipt.update(status="ENTRY_DIAGNOSTIC_ONLY",full_gate_executed=False)
            try:
                subprocess.run([sys.executable,str(ROOT/"scripts/observe_portfolio_entry.py"),
                                "--runtime",str(root),"--output",str(diagnostic)],cwd=root,check=True)
                raw=diagnostic.read_bytes()
                require(json.loads(raw)["status"]=="ENTRY_OBSERVED_FULL_GATE_NOT_RUN","entry observation status")
                receipt.update(status="ENTRY_OBSERVED_FULL_GATE_NOT_RUN",entry_observation_sha256=digest(raw))
            except Exception:
                receipt["status"]="ENTRY_DIAGNOSTIC_FAILED"
                raise
            finally:
                args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
            return
        try:
            if args.home_care_brief or hospital_notice_suite:
                browser=ROOT/"scripts/verify_home_care_regulatory_brief_browser.py"
                oracle=ROOT/"scripts/verify_home_care_regulatory_brief.mjs"
                for path,pin in ((browser,HOME_CARE_BRIEF_BROWSER_BLOB),(oracle,HOME_CARE_BRIEF_ORACLE_BLOB)):
                    body=path.read_bytes()
                    require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==pin,
                            "exact home-care source/browser tests")
                out=args.receipt.parent/"home-care-brief-evidence"
                subprocess.run([sys.executable,str(browser),"--runtime",str(root),"--out",str(out),"--source-only"],check=True)
                unit=subprocess.run(["node",str(oracle),str(root),str(out/"expected-source-rows.json")],
                                    check=True,capture_output=True,text=True)
                contract=json.loads(unit.stdout)
                require(contract["providers"]==3 and contract["exports"]==3
                        and contract["exactRegistryRefusals"]==18 and contract["noPortfolioState"],
                        "exact home-care sources, no portfolio dependency and registry refusals")
                subprocess.run([sys.executable,str(browser),"--runtime",str(root),"--out",str(out)],check=True)
                observed=(out/"report.json").read_bytes()
                q=json.loads(observed)
                fixtures={("home-health","MI","239074"):5,("hospice","CA","051689"):4,("hospice","AK","021500"):6}
                widths=[390,768,1024,1440,1920,2560,3440]
                require(q["status"]=="PASS" and q["widths"]==widths and q["fail_closed_widths"]==[390,1440]
                        and len(q["checks"])==21 and {(r["width"],tuple(r["provider"]),r["export_rows"]) for r in q["checks"]
                             if r["source_parity"] and r["visible_source_links"] and r["registry_exact_return"] and r["dossier_return"]}
                        =={(w,k,n) for w in widths for k,n in fixtures.items()},
                        "exact home-care source rows, browser navigation and registry refusal")
                faults=q["fault_checks"]
                require(len(faults)==4 and {(r["width"],r["source"]) for r in faults if r["intercepts"]>=1}
                        =={(w,source) for w in (390,1440) for source in ("registry","notice")},
                        "cold exact manifest corruption proved by actual network interceptions")
                require(all(q["assets"][Path(k).name]==v for k,v in assets.items()),
                        "exact home-care browser overlays")
                frames={}
                for width in widths:
                    for source,state,ccn in list(fixtures)[:2]:
                        name=f"{width}-{source}-{state}-{ccn}-brief.png"
                        pixels=(out/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                                "rendered home-care brief at the declared width")
                        frames[name]=digest(pixels)
                receipt["home_care_brief_evidence"]={"source_contract":contract,"browser_report_sha256":digest(observed),
                    "checks":q["checks"],"fault_checks":faults,"screenshots":frames}
            if args.hha_pinned_retry or args.nursing_date_default or args.nursing_date_links or args.nursing_same_tag or args.nursing_comparison or args.nursing_severity or args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                subprocess.run(["node",str(ROOT/"tests/verify_hha_pinned_retry.mjs")],check=True)
                receipt["hha_pinned_retry_unit_gate"]="PASS"
            if args.asc_bounded or args.hha_pinned_retry or args.nursing_date_default or args.nursing_date_links or args.nursing_same_tag or args.nursing_comparison or args.nursing_severity or args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                audit=subprocess.run(["node",str(ROOT/"tests/verify_asc_bounded_catalog.mjs"),str(ROOT),str(root/"web")],check=True,capture_output=True,text=True)
                receipt["asc_bounded_population_check"]=json.loads(audit.stdout)
                require(receipt["asc_bounded_population_check"]["population"]==5786 and receipt["asc_bounded_population_check"]["maxConcurrent"]==8,"exact bounded ASC readback")
            if args.nursing_same_tag or args.nursing_comparison or args.nursing_severity or args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                audit=subprocess.run(["node",str(ROOT/"research/check_nursing_same_tag_history_20261209.mjs"),
                                      str(root/"product/product.js"),str(root/"web/cms-nursing-regulatory")],check=True,capture_output=True,text=True)
                receipt["exact_same_tag_population_check"]=json.loads(audit.stdout)
                require(receipt["exact_same_tag_population_check"]["exactRows"]==619069,"exact same-tag oracle")
            if args.nursing_comparison or args.nursing_severity or args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                audit=subprocess.run(["node",str(ROOT/"research/check_nursing_two_record_comparison_20261209.mjs"),
                                      str(root/"product/product.js"),str(root/"web/cms-nursing-regulatory")],check=True,capture_output=True,text=True)
                receipt["nursing_comparison_contract"]=json.loads(audit.stdout)
                require(receipt["nursing_comparison_contract"]["matchedPublicPairs"]==2 and
                        receipt["nursing_comparison_contract"]["exactSourceFieldsCompared"]==20,
                        "exact comparison fixtures and provenance export")
            if args.nursing_severity or args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                expected=ROOT/"research/nursing_scope_severity_coverage_20261209.json"
                audit=subprocess.run([sys.executable,str(ROOT/"research/check_nursing_scope_severity_source_20261209.py"),
                                      str(root/"web/cms-nursing-regulatory")],check=True,capture_output=True)
                require(audit.stdout==expected.read_bytes(),"exact verified official severity-code population receipt")
                receipt["nursing_severity_source_sha256"]=digest(audit.stdout)
                check=subprocess.run(["node",str(ROOT/"research/check_nursing_scope_severity_context_20261209.mjs"),
                                      str(root/"product/product.js"),str(expected)],check=True,capture_output=True,text=True)
                receipt["nursing_severity_contract"]=json.loads(check.stdout)
                require(receipt["nursing_severity_contract"]=={"exactCategoryCases":22,"rejected":32,"coveredHistoricalObservations":619069},
                        "publication labels and refusal of unsupported codes")
            if args.nursing_bookmarks or args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                check=subprocess.run(["node",str(ROOT/"research/check_nursing_evidence_bookmark_storage_20261209.mjs")],
                                     check=True,capture_output=True,text=True)
                receipt["nursing_bookmark_storage_contract"]=json.loads(check.stdout)
                require(receipt["nursing_bookmark_storage_contract"]==
                        {"status":"PASS","invalidPointerCases":21,"corruptCollections":6,"bounded":60,
                         "wholeSourceRowsSaved":False,"legacyKeyUntouched":True},"exact pointer limits and storage isolation")
            if args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                checks=subprocess.run(["node",str(ROOT/"research/check_nursing_chronology_20261209.mjs"),str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["nursing_chronology_contract"]=json.loads(checks.stdout)
                require(receipt["nursing_chronology_contract"]=={"status":"PASS","cases":31,"providerFixtures":0},"strict nursing chronology literals")
            if args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                check=subprocess.run(["node",str(ROOT/"research/check_hospital_timeline_return_20261209.mjs"),str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["hospital_timeline_link_contract"]=json.loads(check.stdout)
                expected_timeline={"status":"PASS","cases":233}
                if hospital_notice_suite:
                    expected_timeline["hospitalNoticeCases"]=15
                require(receipt["hospital_timeline_link_contract"]==expected_timeline,"strict hospital timeline and original route state")
            if args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                oracle=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"facilitysignal-org-dates-oracle.json"
                subprocess.run([sys.executable,str(ROOT/"research/audit_organization_member_chronology_20261209.py"),str(root/"web"),str(oracle)],check=True)
                checks=subprocess.run(["node",str(ROOT/"research/check_organization_member_chronology_20261209.mjs"),str(root/"product/product.js"),str(oracle)],check=True,capture_output=True,text=True)
                receipt["organization_member_chronology_contract"]=json.loads(checks.stdout)
                require(receipt["organization_member_chronology_contract"]=={"status":"PASS","checks":77,"axes":9,"memberCases":1080},"exact organization/date reference coverage")
                oracle.unlink()
            if args.saved_nursing_dates or handoff_or_brief:
                subprocess.run(["node",str(ROOT/"tests/verify_saved_nursing_comparison_render.mjs"),
                                str(root/"product/product.js")],check=True)
                receipt["saved_nursing_comparison_renderer"]="PASS"
                focused=subprocess.run(["node",str(ROOT/"research/check_saved_comparison_date_coverage_20261209.mjs"),
                                        str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["saved_nursing_date_comparison_contract"]=json.loads(focused.stdout)
                require(receipt["saved_nursing_date_comparison_contract"]==
                        {"status":"PASS","chronology_protocol_assertions":443,"axes":9,"unresolved_distinctions":4,
                         "partial_bucket_rejection":True,"cancelled_result_rejected":True},"all saved chronology fixture assertions")
                readback=subprocess.run(["node",str(ROOT/"research/audit_saved_comparison_date_coverage_20261209.mjs"),
                                         str(root),str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["saved_nursing_date_raw_check"]=json.loads(readback.stdout)
                require(receipt["saved_nursing_date_raw_check"]=={"cases":108,"exact_shards":["AZ-7","NY-0"],
                        "may":[2,0,0],"march":[0,8,0],"denial_missing":[0,0,4]},"exact saved chronology raw shard comparison")
            if handoff_or_brief:
                subprocess.run(["node",str(ROOT/"tests/verify_regulatory_compare_handoff.mjs"),str(root/"product/product.js")],check=True)
                receipt["regulatory_search_handoff_contract"]="PASS"
            if brief_runtime:
                check=subprocess.run(["node",str(ROOT/"tests/verify_nursing_facility_evidence_brief.mjs"),str(root/"product/product.js"),str(root/"web/nursing-cycle1-fire-summary.json")],check=True,capture_output=True,text=True)
                receipt["nursing_facility_brief_contract"]=json.loads(check.stdout)
                require(receipt["nursing_facility_brief_contract"]["status"]=="PASS","exact nursing evidence brief logic")

            if args.hha_exact_survey or args.hospice_exact_survey or args.cah_exact_survey or opo_group:
                check=subprocess.run([sys.executable,str(ROOT/"scripts/verify_hha_exact_reported_survey.py"),
                                      str(args.sealed),"--product",str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["hha_exact_survey_source_contract"]=json.loads(check.stdout)
                require(receipt["hha_exact_survey_source_contract"]["reported_groups"]==25398 and
                        receipt["hha_exact_survey_source_contract"]["rows"]==134770,"exact admitted HHA reported groups")

            if args.hospice_exact_survey or args.cah_exact_survey or opo_group:
                check=subprocess.run([sys.executable,str(ROOT/"scripts/verify_hospice_exact_reported_survey.py"),
                                      "--pack",str(root/"web/cms-qcor-hospice"),
                                      "--product-js",str(root/"product/product.js")],check=True,capture_output=True,text=True)
                receipt["hospice_exact_survey_source_contract"]=json.loads(check.stdout)
                hospice=receipt["hospice_exact_survey_source_contract"]
                require((hospice["rows"],hospice["groups"],hospice["rejected"])==(78509,11975,402073),
                        "exact admitted Hospice source groups and selector refusal scope")
            if args.cah_exact_survey or opo_group:
                oracle=(ROOT/"scripts/verify_cah_exact_reported_survey.py").read_bytes()
                require(hashlib.sha1(("blob "+str(len(oracle))+"\0").encode()+oracle).hexdigest()==CAH_EXACT_SURVEY_ORACLE_BLOB,
                        "exact FS-023 source selector oracle")
                (scripts/"verify_cah_exact_reported_survey.py").write_bytes(oracle)
                check=subprocess.run([sys.executable,str(scripts/"verify_cah_exact_reported_survey.py")],
                                      cwd=root,check=True,capture_output=True,text=True)
                cah=json.loads(check.stdout)
                require((cah["source"],cah["admitted_rows"],cah["exact_groups"],cah["historical_directory_candidate_groups"],
                         cah["unlinked_source_groups"],cah["selector_refusals"])==("FS-023",56226,10718,10329,389,337356),
                        "exact admitted CAH source groups and selector refusals")
                receipt["cah_exact_survey_source_contract"]=cah
            if opo_group:
                oracle=(ROOT/"scripts/verify_opo_exact_reported_survey.mjs").read_bytes()
                require(hashlib.sha1(("blob "+str(len(oracle))+"\0").encode()+oracle).hexdigest()==OPO_EXACT_SURVEY_ORACLE_BLOB,
                        "exact FS-021 OPO selector oracle")
                (scripts/"verify_opo_exact_reported_survey.mjs").write_bytes(oracle)
                check=subprocess.run(["node",str(scripts/"verify_opo_exact_reported_survey.mjs"),str(root)],
                                     cwd=root,check=True,capture_output=True,text=True)
                opo=json.loads(check.stdout)
                require((opo["source"],opo["rows"],opo["groups"],opo["tagged_groups"],opo["memo_only_groups"],
                         opo["selector_refusals"],opo["fixture_ordinals"])==("FS-021 OPO",917,263,154,109,10087,[4,5,6]),
                        "exact admitted OPO source groups and selector refusals")
                receipt["opo_exact_survey_source_contract"]=opo
            if survey_registry_group:
                oracle=(ROOT/"scripts/verify_survey_registry_navigation.mjs").read_bytes()
                require(hashlib.sha1(("blob "+str(len(oracle))+"\0").encode()+oracle).hexdigest()==HOME_SURVEY_REGISTRY_ORACLE_BLOB,
                        "exact same-edition survey registry oracle")
                unit=subprocess.run(["node",str(ROOT/"scripts/verify_survey_registry_navigation.mjs")],
                                    check=True,capture_output=True,text=True)
                require(unit.stdout.startswith("PASS: exact same-edition source ordinal"),"exact source-projected registry contract")
                receipt["home_survey_registry_contract"]=unit.stdout.strip()
            if args.saved_survey_comparison or survey_registry_group:
                unit=subprocess.run(["node",str(ROOT/"scripts/verify_saved_survey_comparison.mjs")],
                                    check=True,capture_output=True,text=True)
                require(unit.stdout.startswith("PASS: exact provider/edition"),"exact comparison evidence contract")
                receipt["saved_survey_comparison_contract"]=unit.stdout.strip()
            if args.opo_bookmarks:
                unit=subprocess.run(["node",str(ROOT/"scripts/verify_opo_survey_bookmarks.mjs")],
                                    check=True,capture_output=True,text=True)
                require(unit.stdout.startswith("PASS: exact pointer"),"exact browser-local OPO storage contract")
                receipt["opo_bookmark_storage_contract"]=unit.stdout.strip()
            if args.dossier_skip:
                require(not (root/"web/hcris-financial").exists() and not (root/"product/hcris-financial").exists(),
                        "public-only combined runtime")
                subprocess.run(["node",str(ROOT/"research/portable_evidence_brief_return_20261211.mjs")],cwd=ROOT,check=True)
                for test in ("test_hpt_exact_action_national_20261211.py","test_cmp_notice_exact_hpt_20261211.py"):
                    run=subprocess.run([sys.executable,str(ROOT/"research"/test),str(args.sealed.resolve()),str(root/"product/product.js")],
                                       cwd=root,check=True,capture_output=True,text=True)
                    receipt[test]=json.loads(run.stdout)
                oracle=ROOT/"research/verify_asc_survey_event_20261211.mjs"
                body=oracle.read_bytes()
                require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==ASC_EVENT_ORACLE_BLOB,
                        "exact ASC candidate source selector and export oracle")
                suite=subprocess.run(["node",str(oracle),str(root/"product/product.js"),
                                      str(root/"web/cms-qcor-extension")],
                                     cwd=root,check=True,capture_output=True,text=True)
                scope=json.loads(suite.stdout)
                require(scope=={"files":32,"ids":4482,"obs":61443,"groups":13755,"refs":13755,"largest":67,
                               "neg":27525,"crossId":4,"renderCsv":"pass"},
                        "exact ASC edition, all existing bookmarks and no-substitution controls")
                receipt["asc_exact_source_contract"]=scope
                oracle=ROOT/"scripts/verify_icf_reduced_exact_reported_survey.mjs"
                body=oracle.read_bytes()
                require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==ICF_REDUCED_ORACLE_BLOB,
                        "exact ICF-IID source and export oracle")
                source=subprocess.run(["node",str(oracle),str(root)],cwd=root,check=True,capture_output=True,text=True)
                scope=json.loads(source.stdout)
                require(scope=={"sources":["FS-031"],"providers":6239,"counted":385312,"exactGroups":113034,
                                "memoRows":143667,"refusals":226076,"rowsAdmitted":0},
                        "reduced ICF-IID source groups, accessibility and exact export contract")
                receipt["icf_reduced_source_oracle"]=scope
                oracle=ROOT/"research/verify-exact-dialysis-dossier-export.mjs"
                body=oracle.read_bytes()
                require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==DIALYSIS_DOSSIER_ORACLE_BLOB,
                        "exact national dialysis source/export oracle")
                source=json.loads(subprocess.check_output(["node",str(oracle),str(root)],cwd=root,text=True))
                require([source[k] for k in ("providers","fieldRows","linked","unlinked","pdUnavailable","identityRefusals","cardActions")]
                        ==[7471,37355,2194,5277,3,4,4],"exact dialysis source, qualified identities and optional-source states")
                receipt["dialysis_source_oracle"]=source
                oracle=ROOT/"research/verify-cmp-exact-reference-20261213.mjs"
                body=oracle.read_bytes()
                require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==CMP_REFERENCE_ORACLE_BLOB,
                        "exact CMP candidate source selector and export oracle")
                suite=subprocess.run(["node",str(oracle)],cwd=root,check=True,capture_output=True,text=True)
                scope=json.loads(suite.stdout)
                require(scope=={"accepted":29,"inspected":29,"refusals":145,"sourceRows":28,
                               "source":"0e5c00ba6b5ef1834cd41b12a02db2bb98a7be5a61bc5e1dabe0b53bf9b200e6"},
                        "exact CMP edition, all references, one-row exports and refusal controls")
                receipt["cmp_exact_source_contract"]=scope
                oracle=ROOT/"research/verify-commercial-criterion-coverage-20261213.mjs"
                body=oracle.read_bytes()
                require(hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()==COMMERCIAL_COVERAGE_ORACLE_BLOB,
                        "exact commercial evidence source and export oracle")
                with tempfile.TemporaryDirectory(prefix="public-criterion-comparator-") as refdir:
                    commercial_baseline=Path(refdir)/"accepted-product.js"
                    commercial_baseline.write_bytes(commercial_baseline_bytes)
                    suite=subprocess.run(["node",str(oracle),str(root),str(commercial_baseline),str(root/"product/product.js")],
                                         cwd=root,check=True,capture_output=True,text=True)
                coverage=json.loads(suite.stdout)
                require(coverage=={"passed":13,"unchangedCsvAndCohort":13,"pinnedRequests":12,"emptyJurisdictionStates":4,"preservedJurisdictionTables":9,"nationalExpected":{"dialysis-water":[6959,512,0],"fire-protection":[12177,2506,3],"hospital-emergency":[4501,934,0],"community-health":[10208,34,2167]},"nursingZero":["AK","025039"],"nursingUnknown":["MD","215373"],"hhaUnknown":["AK","027306"]},
                        "exact admitted source classes, unchanged cohort and CSV bytes")
                receipt["commercial_criterion_source_contract"]=coverage
            if args.systems:
                oracle=ROOT/"scripts/check_system_research.mjs"
                require(digest(oracle.read_bytes())==SERVICES_ORACLE_SHA,"infrastructure population oracle")
                proc=subprocess.run(["node",str(oracle),str(root/"product/product.js"),str(root/"web"),
                                     str(ROOT/"research/product_data_utilization_20261201.json")],
                                    cwd=root,check=True,capture_output=True,text=True)
                summary=json.loads(proc.stdout)
                require(summary=={"states":53,"tags":20,"topics":8,"scope":{"first":"2017-01-09","last":"2026-09-17",
                        "providers":12839,"rows":62315},"verifiedExportPositions":62315},"full public citation scope")
                receipt["infrastructure_population"]=summary
                subprocess.run(["node",str(ROOT/"research/portable_evidence_brief_return_20261211.mjs")],cwd=ROOT,check=True)
                out=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"systems-financial-evidence"
                subprocess.run([sys.executable,"-m","scripts.check_snf_public_runtime","--runtime",str(root),"--out",str(out)],
                               cwd=ROOT,check=True)
                receipt["financial_browser"]=json.loads((out/"public-snf.json").read_bytes())
            if args.review:
                require(digest((ROOT/"scripts/check_nursing_review.py").read_bytes())==REVIEW_BROWSER_PIN,
                        "exact date and report checks")
                out=Path(os.environ["RUNNER_TEMP"])/"report-period-evidence"
                subprocess.run([sys.executable,"-m","scripts.check_nursing_review","--runtime",str(root),
                                "--restored","--out",str(out)],cwd=ROOT,check=True)
                receipt["period_browser"]=json.loads((out/"review.json").read_bytes())
                oracle=ROOT/"scripts/check_six_source_surveys.mjs"
                require(digest(oracle.read_bytes())==SURVEY_REVIEW_PIN,"exact survey population test")
                check=subprocess.run(["node",str(oracle),str(root)],cwd=ROOT,check=True,capture_output=True,text=True)
                summary=json.loads(check.stdout)
                require(sum(x["groups"] for x in summary.values())==7531 and sum(x["rows"] for x in summary.values())==29303 and
                        len(summary)==6,"all six reduced survey families")
                receipt["survey_review"]=summary
                receipt["organization_counts"]="separate trusted preparation and live checks required"
                receipt["hospital_accounting"]="separate trusted preparation and live checks required"
            if args.snf_public:
                # The first introduction tests for #676 require its old #650 tar and
                # specific pre-fix behavior. Keep those immutable. All current browser
                # and CSV contracts, including the combined suite, run below.
                subprocess.run(["node",str(ROOT/"research/portable_evidence_brief_return_20261211.mjs")],cwd=ROOT,check=True)
                require(not (root/"web/cms-snf-fy2024").exists(),"no projection before separate trusted read")
                receipt["public_snf_release_gate"]="application only, actual data qualification required on trusted main"
            subprocess.run([sys.executable,str(scripts/"test_greenfield_product.py")],cwd=root,check=True)
            report=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"greenfield-product-evidence/report.json"
            raw=report.read_bytes();result=json.loads(raw)
            require(result["status"]=="PASS" and result["mode"]=="candidate" and
                    result["widths"]==[390,768,1024,1440,1920,2560,3440],"full local candidate browser gate")
            if args.hospital_timeline or args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                receipts={}
                for width in (390,1440):
                    for case in ("hospital-finding-timeline-return","hospital-timeline-restored-filters"):
                        name=f"{width}-{case}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered hospital timeline evidence")
                        receipts[name]=digest(pixels)
                receipt["hospital_timeline_browser_evidence"]=receipts
            if args.nursing_chronology or args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                screenshots={}
                for width in (390,1440):
                    for case in ("nursing-chronology-date-range","nursing-chronology-undated"):
                        name=f"{width}-{case}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered nursing chronology evidence")
                        screenshots[name]=digest(pixels)
                receipt["nursing_chronology_browser_evidence"]=screenshots
            if args.organization_dates or args.saved_nursing_dates or handoff_or_brief:
                files={}
                for width in (390,1440):
                    name=f"{width}-organization-member-chronology.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered organization member chronology evidence")
                    files[name]=digest(pixels)
                receipt["organization_chronology_browser_evidence"]=files
            if args.saved_nursing_dates or handoff_or_brief:
                pictures={}
                for width in (390,1440):
                    name=f"{width}-saved-nursing-chronology-comparison.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered saved nursing comparison evidence")
                    pictures[name]=digest(pixels)
                receipt["saved_nursing_comparison_evidence"]=pictures
            if handoff_or_brief:
                pictures={}
                for width in (390,1440):
                    for case in ("regulatory-search-comparison-selected","regulatory-search-comparison-return"):
                        name=f"{width}-{case}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered regulatory search handoff evidence")
                        pictures[name]=digest(pixels)
                receipt["regulatory_search_handoff_browser_evidence"]=pictures
            if brief_runtime:
                covers={}
                for width in (390,1440):
                    name=f"{width}-nursing-facility-evidence-brief.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered nursing evidence brief")
                    covers[name]=digest(pixels)
                receipt["nursing_facility_brief_browser_evidence"]=covers
                if args.nursing_brief_cycle1 or args.combined_nursing_report or args.mixed_provider_report or hospital_brief_runtime:
                    evidence={}
                    for width in (390,1440):
                        name=f"{width}-nursing-brief-cycle1-fire.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered first-cycle fire brief evidence")
                        evidence[name]=digest(pixels)
                    receipt["nursing_brief_cycle1_browser_evidence"]=evidence
            if args.combined_nursing_report or args.mixed_provider_report or hospital_brief_runtime:
                combined={}
                for width in (390,1440):
                    name=f"{width}-combined-nursing-evidence-report.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered combined nursing evidence report")
                    combined[name]=digest(pixels)
                receipt["combined_nursing_report_browser_evidence"]=combined
            if args.mixed_provider_report or hospital_brief_runtime:
                mixed={}
                for width in (390,1440):
                    name=f"{width}-combined-mixed-provider-evidence-report.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered combined hospital/nursing report")
                    mixed[name]=digest(pixels)
                receipt["mixed_provider_report_browser_evidence"]=mixed
            if hospital_brief_runtime:
                standalone={}
                for width in (390,1440):
                    name=f"{width}-standalone-hospital-evidence-brief.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered standalone hospital evidence brief")
                    standalone[name]=digest(pixels)
                receipt["standalone_hospital_evidence_brief_browser_evidence"]=standalone
            if args.hospital_survey_keys:
                groups={}
                for width in (390,1440):
                    name=f"{width}-hospital-qcor-reported-survey-keys.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered hospital survey-key groups")
                    groups[name]=digest(pixels)
                receipt["hospital_reported_survey_key_browser_evidence"]=groups
            if args.hospital_hpt_brief:
                hpt={}
                for width in (390,1440):
                    name=f"{width}-hospital-price-transparency-evidence-brief.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered hospital price transparency evidence")
                    hpt[name]=digest(pixels)
                receipt["hospital_price_transparency_brief_browser_evidence"]=hpt
            if args.public_notice_row or args.hha_exact_survey or args.hospice_exact_survey or args.cah_exact_survey or opo_group:
                notices={}
                for width in (390,1440):
                    name=f"{width}-exact-cms-public-notice-row.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered exact CMS notice")
                    notices[name]=digest(pixels)

                receipt["public_notice_row_browser_evidence"]=notices
            if args.hha_exact_survey or args.hospice_exact_survey or args.cah_exact_survey or opo_group:
                surveys={}
                for width in (390,1440):
                    name=f"{width}-hha-exact-reported-survey.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered exact HHA reported survey")
                    surveys[name]=digest(pixels)
                receipt["hha_exact_survey_browser_evidence"]=surveys

            if args.hospice_exact_survey or args.cah_exact_survey or opo_group:
                hospice={}
                for width in (390,1440):
                    name=f"{width}-hospice-exact-reported-survey.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered exact Hospice reported survey")
                    hospice[name]=digest(pixels)
                receipt["hospice_exact_survey_browser_evidence"]=hospice
            if args.cah_exact_survey or opo_group:
                cah={}
                for width in (390,1440):
                    name=f"{width}-cah-exact-reported-survey.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered exact CAH reported survey")
                    cah[name]=digest(pixels)
                receipt["cah_exact_survey_browser_evidence"]=cah
            if opo_group:
                opo={}
                for width in (390,1440):
                    name=f"{width}-opo-exact-reported-survey.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")), "rendered exact OPO reported survey")
                    require(next(x for x in result["opo_checks"] if x["width"]==width)["exact_group_csv_and_registry_return"],
                            "exact OPO group export and registry return round trip")
                    opo[name]=digest(pixels)
                receipt["opo_exact_survey_browser_evidence"]=opo
            if args.opo_bookmarks or args.saved_survey_comparison or survey_registry_group:
                bookmarks={}
                for width in (390,1440):
                    name=f"{width}-saved-exact-opo-survey.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "rendered exact-source OPO saved survey")
                    bookmarks[name]=digest(pixels)
                receipt["opo_bookmark_browser_evidence"]=bookmarks
            if args.saved_survey_comparison or survey_registry_group:
                checks=result["saved_survey_checks"]
                require([x["width"] for x in checks]==[390,1440],"exact mobile and desktop saved survey proof")
                screenshots={}
                for check in checks:
                    require(check["record_count"]==4 and check["qualified_programs"]==["FS-021","FS-023","FS-032"]
                            and check["unsupported_preserved"] and check["latest_source_groups_and_csv_parity"]
                            and check["no_page_wide_overflow"]
                            and sorted(r["source"] for r in check["exact_keyboard_round_trips"])==["FS-021","FS-023","FS-032"],
                            "full restored exact comparison, unsupported control and source returns")
                    name=f"{check['width']}-saved-historical-survey-comparison.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "rendered saved historical survey comparison")
                    screenshots[name]=digest(pixels)
                receipt["saved_survey_comparison_browser_evidence"]={"checks":checks,"screenshots":screenshots}
            if survey_registry_group:
                checks=result["survey_registry_checks"]
                expected={(w,v,n) for w in (390,768,1024,1440) for v,n in (("hha-regulatory",40378),("hospice-regulatory",3159))}
                require(len(checks)==8 and {(q["width"],q["survey_program"],q["source_registry_ordinal"]) for q in checks if q["same_edition_return"]}==expected,
                        "exact two-program survey-to-registry keyboard and Back/Forward cases at four widths")
                require({(q["width"],q["survey_program"],q["source_registry_ordinal"]) for q in checks if q["stale_return_refused"]}
                        =={x for x in expected if x[0] in (390,1440)},"stale native return refusal on mobile and desktop")
                screenshots={}
                for w,v,_ in sorted(expected):
                    for phase in ("matched-registry-link","matched-survey-return"):
                        name=f"{w}-{v}-{phase}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                                "rendered exact survey and matched registry return")
                        screenshots[name]=digest(pixels)
                receipt["home_survey_registry_browser_evidence"]={"checks":checks,"screenshots":screenshots}
            if args.saved_notice_review or args.home_care_brief or hospital_notice_suite:
                oracle=(ROOT/"scripts/verify_saved_notices.mjs").read_bytes()
                require(hashlib.sha1(("blob "+str(len(oracle))+"\0").encode()+oracle).hexdigest()==SAVED_NOTICE_REVIEW_ORACLE_BLOB,
                        "exact saved notice source association oracle")
                unit=subprocess.run(["node",str(ROOT/"scripts/verify_saved_notices.mjs")],
                                    check=True,capture_output=True,text=True)
                require(unit.stdout.startswith("PASS: portable edition-bound evidence"),"exact saved-notice provenance and bounded return")
                checks=result["saved_notice_checks"]
                require([x["width"] for x in checks]==[390,768,1024,1440] and all(
                    x["source_rows"]==[42,51,64,65,204,210,244] and x["no_matched_record"]=="335148"
                    and all(x[k] for k in ("same_day_rows_preserved","rescission_kept_separate","exact_row_return","portable_edition_bound_csv"))
                    for x in checks), "four-width exact saved notice records, empty state, provenance and round trip")
                screenshots={}
                for check in checks:
                    for phase in ("review","exact-row","return"):
                        name=f"{check['width']}-saved-historical-notice-{phase}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                                "rendered exact saved notice review, evidence and return")
                        screenshots[name]=digest(pixels)
                receipt["saved_notice_review_browser_evidence"]={"checks":checks,"screenshots":screenshots,"oracle":unit.stdout.strip()}

            if hospital_notice_suite:
                checks=result["hospital_notice_timeline_checks"]
                widths=[390,768,1024,1440,1920,2560,3440]
                require([x["width"] for x in checks]==widths and all(
                    x["source_rows"]==[204,210,244] and x["explicit_no_match"]=="AZ:030094"
                    and all(x[k] for k in ("exact_brief_csv","exact_timeline_csv","exact_date_filter","browser_history"))
                    and x["narrow_pointer_source_visible"]==(x["width"]==390)
                    and x["mixed_provider_export_checked"]==(x["width"] in (390,1440))
                    for x in checks), "exact hospital notice histories, mobile clicks and mixed-provider exports")
                names=[f"{w}-hospital-legal-notice-{p}.png" for w in (390,1440)
                       for p in ("brief","timeline","mixed-source-visible")]
                names.extend(f"390-hospital-legal-notice-{p}-source-visible.png" for p in ("brief","timeline"))
                frames={}
                for name in names:
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "rendered exact hospital notice browser evidence")
                    frames[name]=digest(pixels)
                receipt["hospital_notice_browser_evidence"]={"checks":checks,"screenshots":frames}
            if clia_group_suite:
                widths=[390,768,1024,1440,1920,2560,3440]
                contract={"state":"LA","clia":"19D0463291","event":"KUEJ11","reported_date":"2019-01-11",
                    "edition":"38231292777ec333da8db8055a6b92dc7881cc4083d661564dc5b2f8ebd26d0f",
                    "export_ordinals":list(range(65604,65651)),"memo_rows":1,"page_row_counts":[25,22],
                    "excluded_other_state":"MO","history_and_reload":True,"invalid_key_refusal":True,
                    "visible_rows_and_export":True}
                if clia_round_trip_suite:
                    contract.update(exact_registry_round_trip=True,registry_source_ordinal=274628)
                checks=result["clia_checks"]
                require([x["width"] for x in checks]==widths and all(
                    all(x[k] is True for k in ("exact_state_csv","pagination","registry_candidate",
                        "unmatched_and_mismatch","invalid_date_empty_corrupt"))
                    and x["national_search"]==(x["width"]==1440)
                    and x["exact_reported_group"]==(x["width"] in (390,1440))
                    and x["exact_group_contract"]==(contract if x["width"] in (390,1440) else None)
                    for x in checks),"exact CLIA source-scoped group, CSV and route refusal")
                frames={}
                for w in (390,1440):
                    for kind in ("group","rows"):
                        name=f"{w}-clia-exact-reported-{kind}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible CLIA group and export evidence")
                        frames[name]=digest(pixels)
                receipt["clia_exact_group_browser_evidence"]={"checks":checks,"screenshots":frames}
            if clia_notice_suite:
                checks=result["public_notice_checks"]
                widths=[390,768,1024,1440,1920,2560,3440]
                contract={"notice":181,"registry_ordinal":12189,"groups":7,"group_rows":2,"no_match_notice":132,
                          "exact_group_csv":True,"history_and_reload":True,
                          "preserves_original_notice_when_source_unavailable":True,"wrong_scope_refused":True,"standalone_registry_pin":True}
                require([c["width"] for c in checks]==widths and all(
                    c["clia_notice_bridge"]==(contract if c["width"] in (390,1440) else None) for c in checks
                ),"exact CLIA notice evidence link, export, missingness and corruption handling")
                frames={}
                for w in (390,1440):
                    for suffix in ("bridge","no-match"):
                        name=f"{w}-clia-notice-{suffix}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                                "visible CLIA notice-to-survey and no-match evidence")
                        frames[name]=digest(pixels)
                receipt["clia_notice_bridge_browser_evidence"]={"checks":checks,"screenshots":frames}
            if combined_suite or args.clia_registry_notice_chronology or args.home_care_combined or args.portable or args.snf_financial_inactive:
                history={"same_date_rows":[239,240],"different_date_rows":[22,128],"no_survey_notice":132,
                         "no_notice_registry_ordinal":11988,"exact_csv_all_fields":True,"wrong_ordinal_refused":True,
                         "independent_notice_failure":True,"history_and_reload":True}
                require(all(c["clia_registry_chronology"]==(history if c["width"] in (390,1440) else None) for c in checks),
                        "exact CLIA registry notice chronology, export and isolated failure evidence")
                frames={}
                for w in (390,1440):
                    for suffix in ("notice-chronology","no-notice"):
                        name=f"{w}-clia-registry-{suffix}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible CLIA registry history evidence")
                        frames[name]=digest(pixels)
                receipt["clia_registry_notice_chronology_browser_evidence"]={"checks":checks,"screenshots":frames}
            if combined_suite or args.home_care_combined or args.portable or args.snf_financial_inactive:
                captures={}
                for width in (390,1440):
                    name=f"{width}-combined-home-care-facility-evidence-report.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible exact combined home-care evidence")
                    captures[name]=digest(pixels)
                receipt["combined_home_care_browser_evidence"]=captures
            if combined_suite or args.portable or args.snf_financial_inactive:
                captures={}
                for width in (390,1440):
                    name=f"{width}-portable-public-facility-evidence-report.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible independent public report")
                    captures[name]=digest(pixels)
                receipt["portable_public_facility_report_evidence"]=captures
            if combined_suite:
                widths=[390,768,1024,1440,1920,2560,3440]
                checks=result["dossier_skip_checks"]
                require(checks==[{"width":w,"dossier_unchanged":True,"focus_in_main":True,
                                  "history_unchanged":True} for w in widths],"exact seven-width keyboard skip evidence")
                captures={}
                for w in (390,1440):
                    name=f"{w}-dossier-keyboard-skip.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "actual keyboard-focused dossier capture")
                    captures[name]=digest(pixels)
                receipt["dossier_skip_browser_evidence"]={"checks":checks,"screenshots":captures}
            if combined_suite:
                require(result["hpt_exact_checks"]==[{"width":w,"notice_exact_links":17,"notice_original_no_match":12,
                        "notice_history_roundtrip":True,"brief_exact_row":9158,"exact_csv_rows":1,"unchanged_broad_case_count":3,
                        "timeline_exact_link":True,"wrong_link_no_broad_fallback":3} for w in result["widths"]],
                        "exact HPT and notice links across seven widths")
                receipt["hpt_exact_browser_evidence"]=result["hpt_exact_checks"]
                checks=result["asc_event_checks"]
                widths=[390,768,1024,1440,1920,2560,3440]
                scope={"exact_rows":5,"same_date_sibling_rows":7,"broad_rows":16,"exact_csv":True,
                       "invalid_ref_controls":4,"source_only":True,"history_and_reload":True}
                require(checks==[{"width":w,**scope} for w in widths],
                        "exact ASC evidence, export, sibling separation and refusal at seven widths")
                screenshots={}
                for w in widths:
                    name=f"{w}-extension-asc-exact-survey-event.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "actual ASC capture")
                    screenshots[name]=digest(pixels)
                receipt["asc_exact_browser_evidence"]={"checks":checks,"screenshots":screenshots}
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                captures={}
                for width in (390,768,1024,1440,1920,2560,3440):
                    name=f"{width}-organization-legal-notice-cohort.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"exact organization notice browser journey")
                    captures[name]=digest(pixels)
                for width in (390,1440):
                    for state in ("OH","FL"):
                        name=f"{width}-organization-legal-notice-multi-{state}.png"
                        pixels=(report.parent/name).read_bytes()
                        require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"exact multirecord organization notice browser journey")
                        captures[name]=digest(pixels)
                for width in (390,768):
                    name=f"{width}-organization-notice-readable-member.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"phone/tablet organization member evidence is readable")
                    captures[name]=digest(pixels)
                receipt["organization_legal_notice_browser_evidence"]=captures
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                captures={}
                for width in (390,768,1024,1440,1920,2560,3440):
                    name=f"{width}-emtala-exact-event.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"exact EMTALA exact event browser journey")
                    captures[name]=digest(pixels)
                checks=result["emtala_checks"]
                widths=(390,768,1024,1440,1920,2560,3440)
                require(tuple(c["width"] for c in checks)==widths and all(
                    c["narrow_finding_cards"] is (c["width"]<=800) and c["csv_parity"] is True for c in checks
                ),"exact EMTALA event cards and unchanged verified exports at seven widths")
                for width in (390,768):
                    name=f"{width}-emtala-exact-readable-finding.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible source tags and evidence on narrow EMTALA view")
                    captures[name]=digest(pixels)
                receipt["emtala_exact_event_browser_evidence"]=captures
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                captures={}
                checks=result["cah_checks"]
                widths=(390,768,1024,1440,1920,2560,3440)
                require(tuple(q["width"] for q in checks)==widths,"exact seven-width CAH coverage")
                for check in checks:
                    width=check["width"]
                    h=check["earlier_match_history"]
                    v=h["widths"]
                    require(h["anchor"]=="T30011" and h["source_ordinals"]==[740,751,767]
                            and h["distinct_prior_events"]==["STNE11","93JH11","QAEB11"]
                            and h["exact_csv_and_keyboard_back"] and 0<v["inner"]<=width
                            and v["page"]<=width+1 and (width!=390 or v["content"]>v["inner"]),
                            "original CAH history CSV, navigation and independently restrained table")
                    name=f"{width}-cah-earlier-tag-history.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible earlier CAH tag history")
                    captures[name]=digest(pixels)
                receipt["cah_earlier_tag_history_browser_evidence"]={"checks":checks,"screenshots":captures}
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                captures={}
                checks=result["opo_timeline_checks"]
                widths=(390,768,1024,1440,1920,2560,3440)
                require(tuple(q["width"] for q in checks)==widths,"exact seven-width OPO timeline coverage")
                for check in checks:
                    width=check["width"]
                    require(check["rows"]==917 and check["groups"]==4
                            and check["csv_parity"] is True
                            and check["exact_back_forward_reload"] is True
                            and check["closure_refusals"]==3
                            and check["narrow_timeline_fits"] is (True if width<=800 else None)
                            and check["phone_count_labels_visible"] is (True if width<=540 else None),
                            "exact OPO timeline records, source CSV, visible links and counts, keyboard history")
                    # Exact same-width inspection is still required before release.
                    name=f"{width}-opo-exact-timeline.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible exact OPO survey timeline")
                    captures[name]=digest(pixels)
                receipt["opo_survey_timeline_browser_evidence"]={"checks":checks,"screenshots":captures}
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                widths=[390,768,1024,1440,1920,2560,3440]
                checks=[x for x in result["extension_qcor_checks"] if x["source_id"]=="FS-031"]
                require([x["width"] for x in checks]==widths and all(
                    x["csv_parity"] is True and x["source_state_not_inferred"] is True
                    and x["exact_group_checked"] is True
                    and x["exact_group_visible_columns"]==(2 if x["width"]<=550 else 4)
                    and x["exact_group_mobile_no_scroll"] is (x["width"]<=550) for x in checks),
                    "exact FS-031 groups, source order, retained CSV, navigation and refusals across all widths")
                captures={}
                for width in (390,1440):
                    name=f"{width}-icf-reduced-exact-group.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"visible exact reported FS-031 group")
                    captures[name]=digest(pixels)
                receipt["icf_reduced_exact_group_browser_evidence"]={"checks":checks,"screenshots":captures}
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                checks=result["dialysis_exact_dossier_checks"]
                require([c["width"] for c in checks]==[390,768,1024,1440,1920,2560,3440] and all(
                    c["provider"]==["dialysis","AL","012306"] and c["exact_csv_rows"]==5
                    and c["directory_and_source_hashes"] is True and c["partial_pd_failure"] is True
                    and c["base_pack_refused"] is (True if c["width"] in (390,1440) else None) for c in checks
                ),"exact restored dialysis CSV at seven widths and fail-closed source paths")
                frames={}
                for width in (390,1440):
                    name=f"{width}-dialysis-dossier-evidence-export.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"restored dialysis evidence screenshot")
                    frames[name]=digest(pixels)
                receipt["dialysis_exact_dossier_browser_evidence"]={"checks":checks,"screenshots":frames}
                checks=result["cmp_checks"]
                widths=[390,768,1024,1440,1920,2560,3440]
                scope={"source_index_rows":28,"action_references":29,"csv_parity":True,"candidate_dossier":True,
                       "unmatched_filter":True,"empty_filter":True,"corrupt_shard_rejected":True,
                       "exact_reference":True,"separate_sibling":True,"back_reload":True,"exact_refused":True}
                require(checks==[{"width":w,**scope} for w in widths],
                        "exact CMP references, CSV, sibling isolation and refusal at seven widths")
                screenshots={}
                for w in widths:
                    name=f"{w}-cmp-notice-exact-reference-28-2.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "actual CMP capture")
                    screenshots[name]=digest(pixels)
                receipt["cmp_exact_browser_evidence"]={"checks":checks,"screenshots":screenshots}
                checks=result["commercial_criterion_checks"]
                widths=[390,768,1024,1440,1920,2560,3440]
                nursing=json.loads((root/"web/public-directory/nursing.json").read_bytes())["records"]
                fire=json.loads((root/"web/nursing-cycle1-fire-summary.json").read_bytes())["records"]
                arizona=[fire[r["ccn"]] for r in nursing if r["state"]=="AZ"]
                dialysis=json.loads((root/"web/institutional-evidence.json").read_bytes())["sources"]["dialysis"]
                ix=dialysis["fields"].index("in_center_hemodialysis")+2
                scope={"az_fire_matched":sum(v is not None and v>0 for v in arizona),
                       "az_fire_reported_zero":sum(v==0 for v in arizona),
                       "az_fire_missing":sum(v is None for v in arizona),
                       "az_dialysis_export_rows":sum(x[1]=="AZ" and x[ix]=="reported_yes" for x in dialysis["records"]),
                       "catalog":"tbry-pc2d","catalog_edition":"2026-10-28","processing_date":"2026-10-01"}
                require(checks==[{"width":w,**scope,"distinct_reported_zero_missing_and_dash":w in (390,1440),
                                 "history_and_unavailable_export":w in (390,1440),
                                 "zero_result_jurisdiction_note":w in (390,1440)} for w in widths],
                        "commercial evidence coverage and exports at seven widths")
                captures={}
                for w in (390,1440):
                    name=f"{w}-commercial-criterion-missing.png"
                    pixels=(report.parent/name).read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),
                            "actual commercial coverage capture")
                    captures[name]=digest(pixels)
                receipt["commercial_criterion_browser_evidence"]={"checks":checks,"screenshots":captures}
            if combined_suite or args.snf_financial_inactive:
                require(not (root/"web/hcris-financial").exists(),"financial payload remains absent")
                receipt["financial_public_projection_present"]=args.systems
            if args.systems:
                require(result["system_checks"]==[
                    dict(width=w,exact_finding_and_return=True,zero_results=True,
                         **(dict(complete_rows=90,facilities=65,saved_comparison=True,damaged_shard_withheld=True)
                            if w in (390,1440) else {})) for w in [390,768,1024,1440,1920,2560,3440]],
                    "exact finding, both exports, saved comparison and failure handling")
                receipt["infrastructure_browser"]=result["system_checks"]
            if args.review:
                rejected={}
                for w in [390,768,1024,1440,1920,2560,3440]:
                    pixels=(report.parent/f"{w}-nursing-finding-ambiguous.png").read_bytes()
                    require(len(pixels)>100 and pixels.startswith(bytes.fromhex("89504e470d0a1a0a")),"ambiguous citation refusal")
                    rejected[str(w)]=digest(pixels)
                receipt["refusal_frame_sha256"]=rejected
            receipt.update(status="PASS",report_sha256=digest(raw),layout_checks=len(result["layout_checks"]))
        except Exception:
            receipt["status"]="FAIL"
            raise
        finally:
            args.receipt.write_text(json.dumps(receipt,indent=2)+"\n")
if __name__=="__main__":
    main()

