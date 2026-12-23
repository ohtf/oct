# SPDX-FileCopyrightText: 2026 Open Health Technology Foundation contributors
# SPDX-License-Identifier: Apache-2.0
"""Pinned public inputs. Fetching is explicit and independent of the test suite."""

import hashlib
import os
import re
import tempfile
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import BinaryIO
from urllib.parse import urlsplit


def today() -> date:
    """Use the same UTC calendar day as the documented retrieval and review commands."""
    return datetime.now(UTC).date()


@dataclass(frozen=True)
class Asset:
    filename: str
    url: str
    sha256: str
    size: int

    @property
    def separate(self) -> bool:
        # Preserve the original source in existing manifests. Until the linking
        # terms are resolved, use these pack addresses for provenance only.
        host = (urlsplit(self.url).hostname or "").rstrip(".")
        return any(host == domain or host.endswith("." + domain)
                   for domain in ("orphacode.org", "orphadata.com", "orpha.net"))

    def checked(self, directory: Path) -> Path:
        path = directory / self.filename
        if path.is_symlink() or not path.is_file() or path.stat().st_size != self.size or digest(path) != self.sha256:
            raise ValueError(f"{self.filename}: unexpected input, review the release and rights")
        return path

    def chunks(self, response: BinaryIO) -> Iterator[bytes]:
        while chunk := response.read(1024 * 1024):
            yield chunk

    def fetch(self, directory: Path) -> Path:
        path = directory / self.filename
        if self.separate and not path.is_file():
            raise ValueError(f"{self.filename}: obtain separately, see spec/pilot.md#orphanet-packs and fetch --list")
        if self.separate or path.exists() or path.is_symlink():
            return self.checked(directory)
        with tempfile.NamedTemporaryFile(dir=directory) as tmp:
            with urllib.request.urlopen(self.url, timeout=90) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("expected HTTPS")
                for chunk in self.chunks(response):
                    if tmp.tell() + len(chunk) > self.size:
                        raise ValueError(f"{self.filename}: unexpected size, review upstream release")
                    tmp.write(chunk)
            tmp.flush()
            if tmp.tell() != self.size or digest(Path(tmp.name)) != self.sha256:
                raise ValueError(f"{self.filename}: checksum mismatch")
            os.link(tmp.name, path)  # No replacement of existing files.
        return path


@dataclass(frozen=True)
class ReportSection(Asset):
    """Pin an exact section of a gov.scot publication. Other page bytes vary between requests."""

    modified: str
    start: str
    following: str

    def chunks(self, response: BinaryIO) -> Iterator[bytes]:
        limit = 512 * 1024
        page = response.read(limit + 1)
        marker = self.start.encode()
        if (len(page) > limit or page.count(marker) != 1
                or f'name="dc.date.modified" content="{self.modified}"'.encode() not in page
                or b'/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>' not in page):
            raise ValueError(f"{self.filename}: review publication, date and licence")
        begin = page.index(marker)
        end = begin + self.size
        if not page.startswith(self.following.encode(), end):
            raise ValueError(f"{self.filename}: changed report section boundary")
        yield page[begin:end]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def workspace() -> Path:
    """Do not follow a redirected private workspace into a public tree."""
    directory = Path(__file__).resolve().parents[2]
    for name in (".private", "pilot"):
        directory /= name
        if directory.is_symlink():
            raise ValueError(f"{directory}: expected a private directory, not a link")
        directory.mkdir(mode=0o700, exist_ok=True)
    return directory


def private_folder(directory: Path, name: str, *, create: bool) -> Path:
    """Use one direct child of the private workspace, never an existing destination on write."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("use a lower-case slug for the review directory")
    path = directory / name
    if create:
        path.mkdir(mode=0o700)
    if path.is_symlink() or not path.is_dir():
        raise ValueError("expected an existing private directory, not a link")
    return path


def regular(path: Path) -> Path:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"expected a regular file: {path.name}")
    return path


DO = "https://raw.githubusercontent.com/DiseaseOntology/"
ORPHA = "https://www.orphacode.org/data/"
BSA = "https://opendata.nhsbsa.net/dataset/"

SYMP = Asset(
    "symp.obo", DO + "SymptomOntology/v2026-07-30/src/ontology/symp.obo",
    "09ac08ff1595e671826c6a4b8a5141f4609bea7f71e8393a1fea997bceabcc2b", 231641,
)
SYMP_2019 = Asset(
    "symp-2019.obo", DO + "SymptomOntology/3e608fc859ddac8aa09b4b370845ea295ed81323/symp.obo",
    "c0b4fe3bd85bf5c6e95ed4f8a4fd9341f01985ee2e60ddfda825792e6ab98bdd", 173683,
)
DOID = Asset(
    "doid-base.obo", DO + "HumanDiseaseOntology/v2026-11-30/src/ontology/doid-base.obo",
    "a523b71c85de855451cc70f0b19a2c244af642dcfed4f22539b130df0b629438", 7117693,
)
DOID_2019 = Asset(
    "doid-2019.obo",
    DO + "HumanDiseaseOntology/db7df3ba24270dcb20368beeeec79b9004173f8f/src/ontology/HumanDO.obo",
    "2304836929fbeec0f77ffb04c36476fd741d40904d9e0b22b1d916593aa282b8", 5153555,
)
OBO_SERIES = {
    "SYMP": {
        2019: SYMP_2019,
        2022: Asset("symp-2022.obo",
                    DO + "SymptomOntology/22dc66c8fe0663adbaf4cf4497f26c51114cf985/src/ontology/symp.obo",
                    "8875ef7594305dbb8d964d73f84a5c229823087681f951352fdfd6f95b3b031e", 228356),
        2024: Asset("symp-2024.obo",
                    DO + "SymptomOntology/4e9448c5dbb6f20d74a985d1cd41306dca34859b/src/ontology/symp.obo",
                    "4313a1661d2ba8d44169fead74bab3a1022c91da478a3e8f0656a2714f554bfc", 231033),
        2026: SYMP,
    },
    "DOID": {
        2019: DOID_2019,
        2022: Asset("doid-2022.obo",
                    DO + "HumanDiseaseOntology/c66259eaf82395876dd449ef6cd774a559713cdf/src/ontology/HumanDO.obo",
                    "5e48beccc35df830cab373360a3d9f3894c6d3584909c85d3238586ac9227517", 6064509),
        2025: Asset("doid-2025.obo",
                    DO + "HumanDiseaseOntology/180e20aa120c12fa4d56b6e5016b99afc03b3a26/src/ontology/doid-base.obo",
                    "87f3eb7dfc329d24ce1b35fcad0b20d45d79d4da14c2876f953c8fc3fef3b2bb", 6781156),
        2026: DOID,
    },
}
OBO_EDIT = {
    "SYMP": Asset("symp-edit-2026.owl",
                  DO + "SymptomOntology/aa73475d7d3f34b6591c34f26b9a276f6e91e96b/src/ontology/symp-edit.owl",
                  "6a0014d9a2ed104fe06955d3fa6512da5524d625f2ea48afd091ea787b72bda5", 581370),
    "DOID": Asset("doid-edit-2026.owl",
                  DO + "HumanDiseaseOntology/15b461c7805b044064c1fa436fa90c7bfb99bc00/src/ontology/doid-edit.owl",
                  "c63983c95e6264edec593da24d0d3d69c6701c059b92715fed7e392c568e8c3f", 17434542),
}
# Comparison only. None of these releases is part of either authoring pool.
RGD = "https://raw.githubusercontent.com/rat-genome-database/"
CMO = RGD + "CMO-Clinical-Measurement-Ontology/49cbae146962de0a3e3e32ab3e99ed86fcd9feb4/"
MMO = RGD + "MMO-Measurement-Method-Ontology/f0a8ba9b9847650af96ebf0392507b6906ea90b1/"
MAXO = "https://raw.githubusercontent.com/monarch-initiative/MAxO/"
MEASUREMENT_SERIES = {
    "CMO": {
        2019: Asset("cmo-2019.obo.gz", CMO + "2011-2019/clinical_measurement_20191214_v2.79.obo.gz",
                    "ebb161fee2134e5bbbd91233ae47cf0edf850ef5f117db235cb5a4c92c3361f8", 274094),
        2022: Asset("cmo-2022.obo.gz", CMO + "2022/clinical_measurement_20221022_v2.174.obo.gz",
                    "89c0e1ed948724e13b62049c379e2bd39286fde28738655110dea558cc7b83eb", 334598),
        2025: Asset("cmo-2025.obo", CMO + "2025/clinical_measurement_20251206_v2.260.obo",
                    "3b41c8de035d5614f2bd26dd047a6c6a2bbaeda9230719b7744def836fea31f8", 2569538),
        2026: Asset("cmo-2026.obo", CMO + "clinical_measurement.obo",
                    "9a897fbdcc69d2c2ec15949ac943a3d6fdf2383e16b100c611b2dd6d50c9e183", 2615431),
    },
    "MMO": {
        2019: Asset("mmo-2019.obo.gz", MMO + "2011-2019/measurement_method_20190323_v2.37.obo.gz",
                    "d3cbfe27ab1e2031c031459175a8106e18b4acc07f3f102d73a5ef380c8ebdfa", 68751),
        2022: Asset("mmo-2022.obo.gz", MMO + "2022/measurement_method_20221210_v2.95.obo.gz",
                    "8cd3b8a0510f026fdc27ec4409a79b7898250ed3101f0e6c1dba0a06f032393d", 87492),
        2025: Asset("mmo-2025.obo", MMO + "2025/measurement_method_20251220_v2.169.obo",
                    "1f0c916916d5f67b10baf5c92dcbb0f401486968981b3a3f36c2346f130958f3", 503578),
        2026: Asset("mmo-2026.obo", MMO + "measurement_method.obo",
                    "6d6f1530bb0bb261c2822952275c526bbbc8404c51343384b0153066bfeb001d", 506986),
    },
    "MAXO": {
        2019: Asset("maxo-2019.obo", MAXO + "v2019-11-22/maxo-base.obo",
                    "232374b6b5f3b21bf903495738226966c1695ab9063c853916b4647ffec08dfa", 209779),
        2022: Asset("maxo-2022.obo", MAXO + "v2022-12-19/maxo-base.obo",
                    "04a9491d96dafaba22b84395fb9e5b8abf339f892e08faeb8aa7e21cd6d646d6", 788149),
        2025: Asset("maxo-2025.obo", MAXO + "v2025-04-24/maxo-base.obo",
                    "b63c1a74e8560b5b94af238138ee5c8261612f39f64097b5a428cfe450f17d57", 1074502),
        2026: Asset("maxo-2026.obo", MAXO + "v2026-01-15/maxo-base.obo",
                    "a9a881e74fe5cb9f8d43c63c0a1bcf6e7cfe2a71fd7f9d4834ca04aa28aa0081", 1093805),
    },
}
MAXO_EDIT = Asset("maxo-edit-2026.owl", MAXO + "v2026-01-15/src/ontology/maxo-edit.owl",
                  "d2733bd93bef8ca41fc143863d06d1e2268264bb9b7e9e3551113c42ff7fdb26", 1593026)
MAXO_COMPONENTS = {
    "patterns": Asset("maxo-patterns-2026.owl", MAXO + "v2026-01-15/src/patterns/definitions.owl",
                      "535ed0f10c77e2b6dd1b49281d1c9dedaa1647d9dd741e90f8f675a1ba411e46", 1326875),
    "template": Asset("maxo-template-2026.owl", MAXO + "v2026-01-15/src/ontology/components/maxo-template.owl",
                      "4ecdacacaef5a24004732d5a57ef77ff27a8aff39eb6ad2908f1604c80097776", 59106),
}
UNITS = Asset("uo-2026.obo", "https://raw.githubusercontent.com/bio-ontology-research-group/"
              "unit-ontology/v2026-10-12/uo-base.obo",
              "ca18bbf01eb8d82956b08f28edac07a4c2d84c8c1ed358c64e701aaceae6d9d0", 124917)
ORPHANET = Asset(
    "orpha-2026.zip", ORPHA + "packs/Orphanet_Nomenclature_Pack_EN.zip",
    "c05745e148d6cdb61f0261257550f5b752662b2fdb8a0903767a25b5baa84e6e", 8504723,
)
ORPHANET_2019 = Asset(
    "orpha-2019.zip", ORPHA + "previous_versions/Orphanet_Nomenclature_Pack_EN_2019.zip",
    "c4f8828cf647b497dc2abf27cab78798a581969bfd63bbaad535ba70f9bea663", 3473606,
)
ORPHA_SERIES = {
    2019: ORPHANET_2019,
    **{
        year: Asset(f"orpha-{year}.zip", ORPHA + f"previous_versions/Orphanet_Nomenclature_Pack_EN_{year}.zip",
                    checksum, size)
        for year, size, checksum in [
            (2020, 4351997, "983a83ccb9d6847bfac7afe314d1e99ccf4a399e474a4d84f2c0d13bf005d2f5"),
            (2021, 5681218, "357f3b630bea0811d400fe4940b8e9ea6c02805bee64a4141556b3493eb4e687"),
            (2022, 5886495, "8501b6e1c03037e5768e513becf972477f92e07374f1e293bfc43e25c717b3ca"),
            (2023, 7189830, "829b6a4c9b1e96b4a7557546ca4e48864a3b0adb15752223ccfb1627710e04c0"),
            (2024, 6632255, "8a0f3f69ed4490c91be990b72005d4ba006f09457b55f40e076e13ed574c0388"),
            (2025, 8457181, "200a21930601f384f9479023eb1e6f0a853e7d46ddcd1e0dbc04f6ddb1bdec31"),
        ]
    },
    2026: ORPHANET,
}
# Article versions from PMC Open Access. Separate from the candidate harvest.
ORPHA_PAPERS = {
    version: Asset(f"{version.lower()}.xml",
                   f"https://pmc-oa-opendata.s3.amazonaws.com/{version}/{version}.xml", checksum, size)
    for version, size, checksum in (
        ("PMC12239321.1", 126085, "8ac1f8f97aa557026d265d0853e1317981eccf77440b3a98dd1dc60ab5f8ccd7"),
        ("PMC10822150.1", 73445, "40ed71a3d6f25b3c727f6c348fbc54eabf8a459e83e4213a57356415929df005"),
    )
}
LANGUAGES = {
    lang: Asset(f"orpha-{lang}-2026.zip", ORPHA + f"packs/Orphanet_Nomenclature_Pack_{lang.upper()}.zip",
                checksum, size)
    for lang, size, checksum in [
        ("cs", 7726783, "d27c0375fc466600036968a17f46fe36d062e1e1f8c190c1e0baea9b233d81cb"),
        ("de", 8723133, "cfcd1005f8774066bec7aaac0afb8d9afe935eac88506ccd31163e1b977d8a5d"),
        ("es", 8726106, "bf39c64fb7f12419cf7b9ed57a7a35794791f957f825e62d10cca5d837bc9e52"),
        ("fr", 8758578, "809461ba5e085382e9256895b6ed58d907fc5feb749c104874267e88f10b0b5a"),
        ("it", 8350038, "ebb32827d216ed1b3c00530486cebec89ec9b42e071b868a53cf47e9b9e63534"),
        ("nl", 8839170, "252bc94d973518ea032bab63a9f94d195479efa7ea94478f3571348325cfc11a"),
        ("pl", 8175078, "feb8a206a2c94e5a46fb23c3f62c2fa84423f261ca14654d26ae9e6b66fa24d4"),
        ("pt", 7355152, "0e0e06bad15a689ed6f182e3580445149e73c28f35ae79275457c04de6236392"),
    ]
}
# Current Prescribable Content only. Counts from NLM's corresponding release notes, in RX_TYPES order.
RX_TYPES = ("IN", "PIN", "MIN", "DF", "SCD")
RX_RELEASES = (
    ("2019-12-02", 72944795, "5bd1cb752eb4091ff9241a1dee1c49fde5aca1dca4c9c38c9803dac6faee4ded",
     (5577, 1575, 1082, 115, 12320)),
    ("2020-12-07", 68253844, "2ab74140aa17eecabdd73e90760f57db21a82c40a94127d6559f14ab0a273442",
     (5543, 1617, 971, 117, 11051)),
    ("2021-12-06", 71670507, "bf8678e484de6ec765713a7d4e4d4657f7ebfb81ca5f3f474f2ba684f64d1d2d",
     (5715, 1694, 986, 117, 11245)),
    ("2022-12-05", 71897594, "3fe3fbd055a2c313232fbab0e8ea4b301555fdf36e6f6b7df76fef7e4ebab5c3",
     (5680, 1746, 985, 118, 11445)),
    ("2023-12-04", 73470614, "6614059718cb3b4181797e71b572a2f8a6f1dd19562e622cc6cec226290776c0",
     (5697, 1811, 977, 119, 11608)),
    ("2024-12-02", 73303111, "f47eddb58df9cc4142c4dc354d2c7ac7e0c5343925ef030643f65a68651cbfc5",
     (5781, 1840, 985, 118, 11838)),
    ("2025-12-01", 73172359, "07b085d77e12db7ef3dff561f0e4f8266b5874795e385fc3478a27e238ea0abb",
     (5823, 1916, 980, 121, 12067)),
    ("2026-01-05", 73546012, "b0d7219e7f3fec7a39504aa5b35dd9a7cb231c4a83a9f89eef456808e04ef791",
     (5822, 1919, 982, 121, 12095)),
    ("2026-02-02", 73415677, "8039804c65c2c88d06cb7272dff07f3c9f22f651ca8e0210066b3a726402a7cc",
     (5825, 1923, 981, 121, 12112)),
    ("2026-03-02", 72989013, "73ff4433ee0886ae36e1e9bd670d9a97ad5d86224ddde494ab255bec1b5e34f3",
     (5777, 1911, 978, 121, 12115)),
    ("2026-04-06", 73452841, "f777912634dd2b2581fa830cf5bddac6766dfa28084797a730722895c4c6b6b7",
     (5788, 1916, 978, 121, 12128)),
    ("2026-05-04", 73645176, "d9a8a553065777d61a6c434056526a75471833ffbdf1bf810ceec2c429f3f113",
     (5792, 1918, 962, 121, 12054)),
    ("2026-06-01", 73814435, "66a1f8d347168e009a8296e3b41555a12062d1116e4003d2eaad2ef63f2ded4a",
     (5805, 1921, 962, 121, 12055)),
    ("2026-07-06", 74197746, "e81e29a27575718dc1f0cf80b1371b283bcba53f446f27fc85f74c71def99829",
     (5820, 1924, 962, 121, 12055)),
    ("2026-08-03", 74563744, "ca90484736109dc1551dfdca3b4b9831fabdf8664a16dbbe7d8183e222d71000",
     (5839, 1931, 961, 120, 12059)),
    ("2026-09-08", 74751736, "82cc1679aff08005c6715d68aaf4f6f00a12a14516e6be1c0c2c5950d586fbb4",
     (5844, 1943, 961, 120, 12076)),
    ("2026-10-05", 74994831, "8ed351c29f3cb56bedeb8e2bcb8fa56931f8d7eb88e2280dc9772d7d3eb16977",
     (5874, 1955, 960, 120, 12081)),
    ("2026-11-02", 75032750, "c742a6c4b2995194aa3479400e08a7c1ad707178bfc80fe9c8cd7afa693ae987",
     (5886, 1961, 961, 120, 12098)),
    ("2026-12-07", 75153777, "aed29ece757239fb5fab943ae4ac779576b781c13631b497ad0f370885389487",
     (5904, 1967, 962, 120, 12140)),
)
RX_SERIES = {
    day: Asset(f"rxnorm-{day[:7]}.zip",
               f"https://download.nlm.nih.gov/rxnorm/RxNorm_full_prescribe_{date.fromisoformat(day):%m%d%Y}.zip",
               checksum, size)
    for day, size, checksum, _ in RX_RELEASES
}
RX_COUNTS = {day: dict(zip(RX_TYPES, totals, strict=True)) for day, _, _, totals in RX_RELEASES}
RXNORM = RX_SERIES["2026-12-07"]
OBI_ROOT = "https://raw.githubusercontent.com/obi-ontology/obi/"
OBI = Asset(
    "obi-base-2026.owl", OBI_ROOT + "v2026-11-03/views/obi-base.owl",
    "2c93f507b1dfd0141816230be41c629e80c688fba1ad3bada80f3348b0d42b94", 9034411,
)
OBI_EDIT = Asset(
    "obi-edit-2026.owl", OBI_ROOT + "v2026-11-03/src/ontology/obi-edit.owl",
    "7f0ab45e156bf2f9aff153b2a3cb1d31a7d73835439a906029526cb2ab53265b", 1864557,
)
OBI_2019 = Asset(
    "obi-2019.owl", OBI_ROOT + "c81475c7edcdff96b0ee3ff320d4ea73fc9089b5/obi.owl",
    "a4c7293a40b2c564a4e5d360e6e3b7f4c39f46a31c134292aefc85edd9324d85", 6461986,
)
NCI = "https://evs.nci.nih.gov/ftp1/NCI_Thesaurus/"
NCIT = Asset(
    "ncit-26.11e.zip", NCI + "Thesaurus_26.11e.OWL.zip",
    "65275553f4b060312519d02346ed5c1e2b2ab224cd0a6c414cbc9e4c696e544b", 46012379,
)
NCIT_2019 = Asset(
    "ncit-19.12e.zip", NCI + "archive/2019/19.12e_Release/Thesaurus_19.12e.FLAT.zip",
    "d1308e385f2ec03f4d35ed8f062c49b77135f1681e7fed8299f2ab6fdcdc2044", 11302449,
)
# Keep the original 2019 endpoint checks and both review manifests intact.
OBI_SERIES = {
    "2019-11-12": (
        OBI_2019,
        Asset("obi-edit-2019.owl", OBI_ROOT + "v2019-11-12/src/ontology/obi-edit.owl",
              "a7c6e16168c7f6edeb2a2d5d68b28aa4886f8062c57bc4252d68d27f093f1010", 2975297),
    ),
    "2022-12-14": (
        Asset("obi-base-2022.owl", OBI_ROOT + "v2022-12-14/views/obi-base.owl",
              "f702baf7c64df9db90896e19990ec29228c40c28c0704fd635c9a97b4e503ba8", 8968002),
        Asset("obi-edit-2022.owl", OBI_ROOT + "v2022-12-14/src/ontology/obi-edit.owl",
              "ad2b56369b4962ef9f02b4bbdf3e44ad289a776bb2f46e83ef0a5afc83544aa8", 2160344),
    ),
    "2025-12-18": (
        Asset("obi-base-2025.owl", OBI_ROOT + "v2025-12-18/views/obi-base.owl",
              "ee1f333956cc8bc999c027681b807e2e0c324d7974fcb4142da4ce315975116d", 8379614),
        Asset("obi-edit-2025.owl", OBI_ROOT + "v2025-12-18/src/ontology/obi-edit.owl",
              "7ff134f273a34fc986b9e654b8fa9e6d6daa1d36162ef73fd7af8c02339df35d", 1856359),
    ),
    "2026-11-03": (OBI, OBI_EDIT),
}
NCIT_SERIES = {
    "2019-12-30": ("19.12e", Asset(
        "ncit-19.12e-owl.zip", NCI + "archive/2019/19.12e_Release/Thesaurus_19.12e.OWL.zip",
        "bf8fbb696b16c672940dcb4d983ae987eb9e8e8a764d83af56bfc91a7f869632", 32055714,
    )),
    "2022-12-27": ("22.12d", Asset(
        "ncit-22.12d-owl.zip", NCI + "archive/2022/22.12d_Release/Thesaurus_22.12d.OWL.zip",
        "d0126d750e2da5cfb5225cd5c53a274b778e395273dff8ffd43206294b9349cb", 38219274,
    )),
    "2025-12-29": ("25.12e", Asset(
        "ncit-25.12e-owl.zip", NCI + "archive/2025/25.12e_Release/Thesaurus_25.12e.OWL.zip",
        "85af838328c3089cc7254de6baedfaa5d987ef364bb453fd4100c7d169b4c395", 44806028,
    )),
    "2026-11-30": ("26.11e", NCIT),
}
NCIT_EVENTS = Asset(
    "ncit-26.11e-history.zip", NCI + "cumulative_history_26.11e.zip",
    "bc8cb8cf7bd2f62a932cafc45624a29ded0232d2481c2cf4f30802d91de248dd", 9441197,
)
GP_2024 = Asset(
    "gp-2024-25.tsv", "https://files.digital.nhs.uk/9F/527A2C/SNOMED_code_usage_2024-25.txt",
    "d3ee08e22be0d647d920463fde33a4896dcc4338e954c0aa567b36487c8d2b0e", 10626396,
)
GP_2025 = Asset(
    "gp-2025-26.tsv", "https://files.digital.nhs.uk/A6/20567E/SNOMED_code_usage_2025-26.txt",
    "32db7f2b7153d74c634221a24662281b9770f401f29080234a2b14383465c101", 11827813,
)
# NHS England reports forward mapping of older Read data before 2019.
GP_SERIES = (
    Asset("gp-2019-20.tsv", "https://files.digital.nhs.uk/8F/882EB3/SNOMED_code_usage_2019-20.txt",
          "9348fee0fdaa36cc4a1493317cfd9634d3db8bc279a4ce07b7760a98c1ea69c0", 7394012),
    Asset("gp-2020-21.tsv", "https://files.digital.nhs.uk/8A/09BBE6/SNOMED_code_usage_2020-21.txt",
          "19a9b73c010e973309a7f394ba50741eeb34b5b0fed2971802fce8b246341731", 8181705),
    Asset("gp-2021-22.tsv", "https://files.digital.nhs.uk/71/6C02F5/SNOMED_code_usage_2021-22.txt",
          "98a934adcd3c4087275bdb90b5e148ca51671a0d3f0324b42a7333f6c1501010", 10053754),
    Asset("gp-2022-23.tsv", "https://files.digital.nhs.uk/09/E1218D/SNOMED_code_usage_2022-23.txt",
          "2e1b9e57dfe0a6692d0bfd9a30881fb0f44bb4b64b125f5fe63c77cbdc2a4c38", 10177948),
    Asset("gp-2023-24.tsv", "https://files.digital.nhs.uk/B8/7D8335/SNOMED_code_usage_2023-24.txt",
          "45f89b20c3e3a475b472f9262cf24db0930c49c1a070588c9957d783e69c2d83", 10753705),
    GP_2024, GP_2025,
)
ECDS_2023 = Asset(
    "ae-2324-ecds-open-data-csv.csv", "https://files.digital.nhs.uk/77/2ED6D3/AE_2324_ECDS_open_data_csv.csv",
    "45848da3515df8edf48c100d7b34e164582dab9510fc1f73a7320282f1c3a60a", 13132881,
)
ECDS_2025 = Asset(
    "ae-2526-ecds-open-data-csv.csv", "https://files.digital.nhs.uk/C0/04ACD8/AE_2526_ECDS_open_data_csv.csv",
    "2292658eb43f11672c87f06e06a4a21fc8b69c0d5b5101469501bb7ae344b432", 47476792,
)
PROVIDERS = {
    2022: Asset("ae-2223-provider.csv", "https://files.digital.nhs.uk/6A/35E030/AE2223_ECDS_pla_csv_v3.csv",
                "58fad3c9c3c58ada5c7721fe0d814e03962fb5e16bc7b2cd242d0dc8bcfba923", 35148496),
    2023: Asset("ae-2324-provider.csv", "https://files.digital.nhs.uk/A3/89C26F/AE_2324_ECDS_pla_output.csv",
                "b146a8ae76b518829c7dd8bde11a519125c88afa53c5eed9805aa893a517c39e", 43790261),
    2024: Asset("ae-2425-provider.csv", "https://files.digital.nhs.uk/45/16564D/AE_2425_ECDS_pla_output.csv",
                "7d9b5d9d2a5b68106db8c9c2f0480cbf8f4d2babfc75b812bf19261ee4d080fb", 50936042),
    2025: Asset("ae-2526-provider.csv", "https://files.digital.nhs.uk/A4/F3A6CF/AE_2526_ECDS_pla_output.csv",
                "85cf6c23704f445027be84fc7144d95e09e1f3b0d2a6adf51460150888fd0b76", 60846489),
}
CSDS = {
    2023: (
        Asset("csds-sep23-exp-dq.csv", "https://files.digital.nhs.uk/A6/F91C76/csds-sep23-exp-dq.csv",
              "a0216b3d8e79722793ecc0d58672aa8d2bdac76c96a20c0d83c2da3f5b32c027", 6281357),
        Asset("csds-sep23-exp-core-data.zip", "https://files.digital.nhs.uk/CA/E46AC9/csds-sep23-exp-core-data.zip",
              "fbbe8ca5f30e05c863cd5187d4bccdceeb6aaa776350248017698d245bd86d89", 2792256),
    ),
    2024: (
        Asset("csds-sep24-exp-dq.csv", "https://files.digital.nhs.uk/DD/D883E9/csds-sep24-exp-dq.csv",
              "acc8f76c8f460605104d85e740083ea0d9d9af75ee829a2e612adc478163f14a", 6637436),
        Asset("csds-sep24-exp-core-data.zip", "https://files.digital.nhs.uk/35/B8D88D/csds-sep24-exp-core-data.zip",
              "b950e6001bb2790bad916ddad59cf71304159c1c3f8a0c89e068386b2f9734ce", 2855068),
    ),
    2025: (
        Asset("csds-sep25-exp-dq.csv", "https://files.digital.nhs.uk/A8/BF1FA7/csds-sep25-exp-dq.csv",
              "60a7a4426f742473ad279fa215719610565047af6851d7de12585d46113a7bac", 6278687),
        Asset("csds-sep25-exp-core-data.zip", "https://files.digital.nhs.uk/8D/B94F73/csds-sep25-exp-core-data.zip",
              "9380f8b81328dcaa0bef51b18ed9b281919508f03a24e137249624aa25d5d9be", 2905345),
    ),
    2026: (
        Asset("csds-sep26-exp-dq.csv", "https://files.digital.nhs.uk/76/4B97AB/csds-sep26-exp-dq.csv",
              "e9720a66e733958853248de3a29bb196f837977b5a992b4e0b9b3bcb9aa0fcd9", 6102603),
        Asset("csds-sep26-exp-core-data.zip", "https://files.digital.nhs.uk/5B/94EA24/csds-sep26-exp-core-data.zip",
              "b6b0bf57b9fe0a4f66f17cfa50548591766d4606bb9d775db851629981ad03fb", 2891498),
    ),
}
CDC = "https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/"
CDC_2025 = Asset(
    "cdc-2025-26.csv", CDC + "06/CDC-Activity-by-Provider-2025-26_Closedown.csv",
    "1443008d7e6b1e5a18c0316bb44bd449bb9aeeda273cad33ec32b0dab3876a6f", 1666002,
)
CDC_2026 = Asset(
    "cdc-2026-27.csv", CDC + "12/CDC-Activity-by-Provider-2026-27_October.csv",
    "aa1be13cb8f00280de55976208f315d47c36e8489c22507b032745446e01fa09", 1116355,
)
SCOTLAND = "https://www.gov.scot/publications/"
LABORATORIES = {
    "phase_2": ReportSection(
        "ndog-phase-2-table-1.html", SCOTLAND + "demand-optimisation-laboratory-medicine-phase-ii-report/pages/5/",
        "a6411533ad8b642bd06ff104f1f403b0b447fcf7b448fdf0723fa33d3dba4631", 6307,
        "2019-11-22 09:30", "<table border=", " \n  <p>Data on individual",
    ),
    "phase_3": ReportSection(
        "ndog-phase-3-appendix-b.html", SCOTLAND + "national-demand-optimisation-group-ndog-phase-3-report/pages/10/",
        "f3f4c317b0cabc548148e9f6f7070b28cf46c484200b7467cc789d89d6049c18", 3566,
        "2021-03-24 09:00", "<h3>10.2 Appendix B", "<h3>10.3 Appendix C",
    ),
    "phase_4": ReportSection(
        "ndog-phase-4-annex-g.html",
        SCOTLAND + "national-demand-optimisation-group-ndog-demand-optimisation-laboratory-medicine-phase-iv-report/pages/14/",
        "38c187fb2b00bf1579ca0d16fed84f59e3d0930c9283f845804c42f2e1f7b90b", 2530,
        "2021-10-11 09:00", "<h3>Level 2", "</div>",
    ),
}


def _hospital(path: str, checksum: str, size: int) -> Asset:
    return Asset(path.rsplit("/", 1)[1], "https://files.digital.nhs.uk/" + path, checksum, size)


# Open data (primary position) and the corresponding workbook (all positions).
HOSPITAL = {
    "diagnosis": {
        "2023-24": (
            _hospital("7B/BCBF63/hosp-epis-stat-admi-diag-2023-24.csv",
                      "21a6654347036da041f99dfe6e0bbe99a8ef666716867a39d7c2e2456078d052", 16031956),
            _hospital("A5/5B8474/hosp-epis-stat-admi-diag-2023-24-tab.xlsx",
                      "fe3f2b7b97914ac7eaf35d1138d9208b5c1aa406340511ed373595997db256df", 6171713),
        ),
        "2024-25": (
            _hospital("29/A12D21/hosp-epis-stat-admi-diag-2024-25.csv",
                      "7090c8602696ef13ef4ea9b2f2383d16aada8ca3d48ea287033358db0f600df3", 23955857),
            _hospital("CC/EA025D/hosp-epis-stat-admi-diag-2024-25-tab.xlsx",
                      "b1f4085707126f9f4d4f2d9725718b590a07ac36073bd207f4d34093fdaf5339", 7559018),
        ),
        "2025-26": (
            _hospital("8B/C76110/hosp-epis-stat-admi-diag-2025-26.csv",
                      "18d993d31a99205c7642087964d19641379ec6879d6e5f609a7286e5e9e7426a", 24030798),
            _hospital("93/0AF1FC/hosp-epis-stat-admi-diag-imd-2025-26-tab.xlsx",
                      "bac11bdad87fc3f229c3eecfe1cbf49d66ec84a64d6fa3386377f38396836812", 7903219),
        ),
    },
    "procedure": {
        "2023-24": (
            _hospital("0B/553EEF/hosp-epis-stat-admi-proc-2023-24.csv",
                      "e1abbc7f3e81369a3674c1241ec0e2e733d8b31fa2c8a99991a26e39d770c02d", 14956893),
            _hospital("92/DB66C9/hosp-epis-stat-admi-proc-2023-24-tab-v2.xlsx",
                      "66fa553a033f9a58854fea75e9705e2a188aa492fb8a8041a02c57485af519e4", 5066732),
        ),
        "2024-25": (
            _hospital("56/A43CF2/hosp-epis-stat-admi-proc-2024-25.csv",
                      "70af4f7bb79e7aebaf395b77e4599ab77197f424ed866b6396664bd52cfd1ede", 16100278),
            _hospital("6D/C40538/hosp-epis-stat-admi-proc-2024-25-tab.xlsx",
                      "d49cdac18454159f928d3d851ddc932fa52369e7e96aedd3a90022ea3562e8ab", 4929377),
        ),
        "2025-26": (
            _hospital("F8/2E9779/hosp-epis-stat-admi-proc-2025-26.csv",
                      "1e6e0206cdad85635f5ebcdaf34e792784df4e4ba323c31b83972e5f450ec03b", 15838681),
            _hospital("42/F2F800/hosp-epis-stat-admi-proc-2025-26-tab.xlsx",
                      "f277f947067f88ab06efec5a20ce22e468568b895c8ccb3b981e5ec5b2be2f32", 4891628),
        ),
    },
}
PCA = Asset(
    "pca-2026-10.csv",
    BSA + "358e443c-b299-4370-aed4-eca63ce3ba68/resource/bf9dc54f-4496-4eb3-93d5-48d358d49c99/download/pca_202610.csv",
    "3218cbcddbfb5213a89789f0ed8cabad5b9d6d533f4a01e8d1df0d3aa16d86ea", 231977591,
)
PRESCRIBING_MAP = Asset(
    "prescribing-map-2026-10.csv",
    BSA + "ba1799d5-fac1-4432-8f76-ab7dfbb3e2f8/resource/d22c19d5-d610-4a9a-bfb0-9ce4a11f3929/download/bnf_snomed_mapping_data_202610.csv",
    "e01baff79933f78281fbd90d6e8ddd295053d08ee30381cf2774fffcfa46ae34", 99393976,
)
PCA_JUNE = Asset(
    "pca-2026-06.csv",
    BSA + "358e443c-b299-4370-aed4-eca63ce3ba68/resource/b7854c66-7925-4e4d-809d-e6b7f5e37c1c/download/pca_202606.csv",
    "dace35adf347a1cad87dd856ad8be89c24b69eace520bc56d04c7b39c4450686", 233903829,
)
PRESCRIBING_MAP_JUNE = Asset(
    "prescribing-map-2026-06.csv",
    BSA + "ba1799d5-fac1-4432-8f76-ab7dfbb3e2f8/resource/aa0b2fef-ea4e-4f8f-9df1-269cecc7e293/download/bnf_snomed_mapping_data_202606.csv",
    "a713d0299a8e484760c6cafeda71fb98d5ddc685bfcb6e03a89a31f7b0092e6d", 98894736,
)
SCMD_JUNE = Asset(
    "scmd-2026-06.csv",
    BSA + "74f3e468-095b-44c0-b957-f3766a92514e/resource/5f83f6bf-ee5d-4698-9c50-3ac464a92b11/download/scmd_provisional_202606.csv",
    "36adcf0da49e19766f571800dbdb4466c014c9e3bc3f99de57228116715fa0a2", 42159058,
)
SCMD_OCTOBER = Asset(
    "scmd-2026-10.csv",
    BSA + "74f3e468-095b-44c0-b957-f3766a92514e/resource/63507eea-2de9-4657-846a-cb5c22f9c5ad/download/scmd_provisional_202610.csv",
    "2613b47bd15e6d53a796c166f77ec6e5d5fe157e28a6420fb8bfe28f2132bf84", 42737282,
)


def _october(year: int, stem: str, resource: str, size: int, checksum: str) -> Asset:
    dataset, prefix = {
        "pca": ("358e443c-b299-4370-aed4-eca63ce3ba68", "pca"),
        "scmd": ("74f3e468-095b-44c0-b957-f3766a92514e", "scmd_wip" if year == 2022 else "scmd_provisional"),
        "scmd-final": ("b63be82b-8764-484a-82a1-155b050586da", "scmd_final"),
    }[stem]
    url = f"{BSA}{dataset}/resource/{resource}/download/{prefix}_{year}10.csv"
    return Asset(f"{stem}-{year}-10.csv", url, checksum, size)


# Keep the two versions of the same month's stock records separate.
OCTOBERS = {
    2021: (
        _october(2021, "pca", "b299eb62-beb5-423a-a7a3-13c5b94ef1f8", 231725658,
                 "7536935cd9edcfdfc250807f945e4ef666b6e017030a3aeecde392f04374257e"),
        _october(2021, "scmd", "0b963c8c-67bc-4d8a-8f23-6832b1c50ab5", 34539389,
                 "c3480632b53f158388e4ea01984fb6478f73e454b681b9d8b1ad8d5cb6df7134"),
        _october(2021, "scmd-final", "a40f7899-3514-4681-83b3-b51a80f49eeb", 34905494,
                 "c2863f3270d2f7d5b3f2c983e887f2f672f87fc1cf89d831cfdbe4a45c64e4a0"),
    ),
    2022: (
        _october(2022, "pca", "cab29791-e27b-4a35-bf56-e4d9da1d8b90", 244680618,
                 "8bd468a20f3cb26c7a00b950ce319d24d21dddc029f4020a674c23a7338b1fcd"),
        _october(2022, "scmd", "707b9d2f-960d-46ad-aa8d-734e95de33f7", 33412975,
                 "685d43a292276f700b069654959c586e066ef79d7277c2d7bb74937c0e3305e5"),
        _october(2022, "scmd-final", "926ff03d-90d3-4634-852e-2e487a9d9107", 35017262,
                 "3de79d15e43986d22732051a5d7cfbdcdbc178368750dc98e402303d0e023ccc"),
    ),
    2023: (
        _october(2023, "pca", "61237af0-1350-436a-a4d6-db2633958653", 245432485,
                 "b503d361664445844d35dc1c281d47a01d63cf00639a13b332fcb24595fd001b"),
        _october(2023, "scmd", "3ce28089-9a5f-416d-87f1-b991ad3a6a8e", 34646597,
                 "35c567a8075ce561237e4e0690eeca927e994ba9f749d0b7074ef98ad7c22558"),
        _october(2023, "scmd-final", "d6661a12-6198-4af3-b720-5be53cac670a", 35504121,
                 "23d5627088de22ecdff6e4511edbd8d8f8e7eb4629c0516ba87af0b2716f737e"),
    ),
    2024: (
        _october(2024, "pca", "5f6d1911-8510-4419-bf0c-50e038266eb9", 258346246,
                 "0f9a31e478c626315646c44139affd937668c06afe2d594076dcb7fd4a735c49"),
        _october(2024, "scmd", "207278a2-aa9c-45d4-a5a6-2bbf484324cb", 36065762,
                 "27ccbe871d31f09af24d7f5a787e76e62e579542cfe4063f4a5af855aeaf372a"),
        _october(2024, "scmd-final", "88763d12-f7cb-4f61-8f69-770c9493ddde", 36333568,
                 "ae0c2ef1db1f175462c358a80c74793fd763f87fe54b6cdb0e60c9edd7566e1b"),
    ),
    2025: (
        _october(2025, "pca", "b7e09a8f-05db-4665-9c68-0f96d6108a9f", 257836852,
                 "7ee9ff99902d902e03da279667e51fcf6c33d9f54beaec6900696d897497fac4"),
        _october(2025, "scmd", "bd3d1360-6916-4b56-8c0e-7daef1a801f5", 35884062,
                 "198463e6144a078e3504b60b08eda110f4a820aad207e59f6a47981b28db43b7"),
        _october(2025, "scmd-final", "0d39f680-5bc3-4ff0-8fe8-684734d1a990", 36254004,
                 "9f916369481f022571681404ffba3b83462ead5628a8910f03a6a75e08fc0c1d"),
    ),
}
EMERGENCY = (ECDS_2023, ECDS_2025, *GP_SERIES[1:])
SETTINGS = (*EMERGENCY, *(asset for month in OCTOBERS.values() for asset in month))


def _mesh(edition: str, size: int, checksum: str) -> Asset:
    folder, ext = ("MESH_FILES", "xml") if edition == "2027" else (edition[:4], "gz")
    filename = f"desc{edition}.{ext}"
    url = f"https://nlmpubs.nlm.nih.gov/projects/mesh/{folder}/xmlmesh/{filename}"
    return Asset("mesh-" + filename, url, checksum, size)


# English descriptor XML. Check both 2022 archive variants without assuming their order.
MESH = {
    "2019": _mesh("2019", 15671542, "10b7eee659c345365e7c545ec17afae0ca64a787a482b5429cd30f8deadcfb5f"),
    "2020": _mesh("2020", 15857500, "2a73faf1394cb91cb5ace54dbbd131568db7eae3896c2714148e61900583d3a2"),
    "2021": _mesh("2021", 16189228, "97de49d3263b5c9a03ab0f08ee4c2440603263d90d0b43b9fc7f92bfde565212"),
    "2022": _mesh("2022", 16390225, "0952bb7bb4cba2ccbe7cf3ddd7d3ce6bd88154f328e67f73cc090acebbbe3e62"),
    "2022V2": _mesh("2022V2", 16389366, "505abf558d0f619947b602dbf8bc2bff327cdbd33a5050666446a0ef11b61580"),
    "2023": _mesh("2023", 16565955, "3effe4604492ed978b910c9032dfd4ca2b14eceb3dee94ee146a0863635ef099"),
    "2024": _mesh("2024", 16742384, "f141dff3ac09ca325b4215fa9a4380cd582078ef23f4f0efb320b994bf5ed80e"),
    "2025": _mesh("2025", 16840289, "99285a75544779de23747f062830b8e36746bdfc5fc44a25ece5855172439c8f"),
    "2026": _mesh("2026", 16812612, "ccd4d0d33bebfd4c836a59e7dd0c635b1d4e20c4f5a6abc55e2eb0ba4c8716dd"),
    "2027": _mesh("2027", 314070625, "00b79e2785b9f2ffb344cb7f6681e0ff5b9344c0858637d89b6b5687d4a79cbe"),
}

# Preserve the two original harvest groups. Only the historical comparison
# needs the extra releases, and only its spelling comparison reads NHS data.
CANDIDATES = (SYMP, SYMP_2019, DOID, DOID_2019, ORPHANET, ORPHANET_2019, RXNORM)
INVESTIGATIONS = (OBI, OBI_EDIT, OBI_2019, NCIT, NCIT_2019)
HISTORY_SOURCES = tuple(dict.fromkeys((
    *CANDIDATES, *INVESTIGATIONS,
    *(asset for editions in OBO_SERIES.values() for asset in editions.values()),
    *ORPHA_SERIES.values(), *RX_SERIES.values(),
    *(asset for pair in OBI_SERIES.values() for asset in pair),
    *(asset for _, asset in NCIT_SERIES.values()),
)))
# Separate, aggregate-only comparison. No new fields in either review pool.
ALTERNATIVE_SOURCES = tuple(dict.fromkeys((
    *CANDIDATES, *INVESTIGATIONS, *OBO_EDIT.values(), *LANGUAGES.values(),
    *(asset for _, asset in NCIT_SERIES.values()),
    *(asset for series in MEASUREMENT_SERIES.values() for asset in series.values()),
    MAXO_EDIT, *MAXO_COMPONENTS.values(), UNITS,
)))
ALTERNATIVES = (*ALTERNATIVE_SOURCES, GP_2024, GP_2025, ECDS_2025, *LABORATORIES.values())
GROUPS = {
    "candidates": CANDIDATES,
    "investigations": INVESTIGATIONS,
    "investigations-history": (*(asset for pair in OBI_SERIES.values() for asset in pair),
                               *(asset for _, asset in NCIT_SERIES.values()), NCIT_2019, NCIT_EVENTS),
    "history-supply": (*HISTORY_SOURCES, GP_2024, GP_2025, ECDS_2025),
    "alternatives": ALTERNATIVES,
    "mesh": (*MESH.values(), *ALTERNATIVES),
    "recognition": (*CANDIDATES, *INVESTIGATIONS, GP_2025, ECDS_2025),
    "gp": (GP_2024, GP_2025),
    "gp-series": GP_SERIES,
    "emergency": EMERGENCY,
    "emergency-wording": (ECDS_2023, ECDS_2025, GP_2025, PROVIDERS[2025]),
    "centres": (CDC_2025, CDC_2026),
    "community": tuple(asset for pair in CSDS.values() for asset in pair),
    "laboratories": tuple(LABORATORIES.values()),
    "measurements": (*(asset for series in MEASUREMENT_SERIES.values() for asset in series.values()),
                     MAXO_EDIT, *MAXO_COMPONENTS.values(), UNITS, *GP_SERIES, ECDS_2025, *LABORATORIES.values()),
    "hospital": tuple(asset for years in HOSPITAL.values() for pair in years.values() for asset in pair),
    "orpha-history": tuple(ORPHA_SERIES.values()),
    "orpha-publications": (*ORPHA_SERIES.values(), *ORPHA_PAPERS.values()),
    "obo-history": (*OBO_SERIES["SYMP"].values(), *OBO_SERIES["DOID"].values(), *OBO_EDIT.values()),
    "rxnorm-history": tuple(RX_SERIES.values()),
    "translations": (ORPHANET, *LANGUAGES.values()),
    "dispensing": (PCA, PRESCRIBING_MAP, RXNORM),
    "medicines": (PCA_JUNE, PRESCRIBING_MAP_JUNE, SCMD_JUNE, PCA, PRESCRIBING_MAP, SCMD_OCTOBER),
    "settings": SETTINGS,
    "providers": (*SETTINGS, *PROVIDERS.values()),
    "provider-transfer": (ECDS_2023, ECDS_2025, *GP_SERIES[3:5], *PROVIDERS.values()),
}
