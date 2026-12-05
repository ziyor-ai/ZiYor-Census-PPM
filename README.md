# ZiYor Census PPM v1.0.0

ZiYor Census PPM is a lossless preprocessor for the English Wikipedia benchmark file `enwik9`. It reorders articles, extracts census values and revision metadata into separate streams, and replaces repeated references to the current page title with reversible tokens. Dmitry Shkarin's Durilca'kingsize supplies the PPM backend. The main text stream uses order 41 with `-m13000 -o41 -t2`.

| enwik9 measurement | Bytes |
| --- | ---: |
| Compressed archive (`archive.wnc`) | 122,694,259 |
| ZIP containing everything specific to the decoder, including its dictionary | 509,628 |
| **Archive plus decoder** | **123,203,887** |

The total is 4,579,408 bytes (3.584%) smaller than the 127,783,295-byte Durilca'kingsize entry in the [Large Text Compression Benchmark](https://mattmahoney.net/dc/text.html#1277). These are author measurements for enwik9. No enwik8 result is available for this version.

## Retrieve and verify

Download the [v1.0.0 source and archive](https://github.com/ziyor-ai/ZiYor-Census-PPM/releases/tag/v1.0.0). Extract the source, place `archive.wnc` next to this README, and run the following commands in that directory.

```sh
python3 build_decoder.py
python3 reproduce.py verify-files
```

The builder retrieves the [original Durilca decoder distribution](https://mattmahoney.net/dc/durilca4_decoder.zip) and packages its executable and dictionary with the preprocessing source. To use a local download, run `python3 build_decoder.py --vendor /path/to/durilca4_decoder.zip`. The builder checks the complete ZIP against the reference SHA-256 before writing it. The reference ZIP was reproduced using Python's zipfile and zlib 1.2.12.

| File | SHA-256 |
| --- | --- |
| archive.wnc | `39e58406c73954a3936e63c6d116cb0e6a0080df81817df23ae4516671f606ad` |
| decoder.zip | `582711d008c3cedbf3ca7e1f11c896f2788a31808f70344300e10f02327d73b3` |
| Recovered enwik9 (1,000,000,000 bytes) | `159b85351e5f76e60cbe32e04c677847a9ecba3adc79addab6f4c6c7aa3744bc` |

## Decode offline

Use x86-64 Linux, Python 3.10 or later, GCC with C++17 support, and 64-bit Wine with its built-in MSVCR90. Allow memory for the 13,000 MiB main model and several gigabytes of temporary disk space. If Wine is outside PATH, set `WPP_WINE` to the absolute path of the Wine launcher.

With the dependencies installed, only `archive.wnc` and `decoder.zip` are needed. Run in an empty working directory containing these two files.

```sh
unzip decoder.zip -d decoder
python3 decoder/decode.py archive.wnc recovered-enwik9
sha256sum recovered-enwik9
```

Two runs in fresh directories and one repeat restored the original billion bytes. Each result passed a byte-for-byte comparison and the SHA-256 check. Elapsed times were 1,792, 1,785 and 1,728 seconds on an Intel Xeon Platinum 8470Q, Ubuntu 22.04 and Wine 6.0.3.

## Reproduce the archive from enwik9

Use the source directory from the verification step. Obtain the [original enwik9](https://mattmahoney.net/dc/textdata.html) and the [Durilca encoder distribution](https://mattmahoney.net/dc/durilca_kingsize.rar). Extract `DURILCA.exe` from that RAR and place it next to this README as `DURILCA-encoder.exe` (SHA-256 `466b114de9473943ec8edb49f470e43cdf856b16080fd536ccaff00d097d52ae`). The page order file in this repository is used only during encoding. The decoder restores the original order from the page IDs.

```sh
python3 reproduce.py encode /path/to/enwik9 rebuilt.wnc
cmp archive.wnc rebuilt.wnc
```

A complete re-encode and hash check took about 26 minutes on the test machine and reproduced the release archive byte for byte. The main Durilca encoding process took 1,383.94 seconds and reached 11,960,848 KiB peak resident memory. See [benchmark.json](benchmark.json) for the recorded results.

## Credits and licenses

ZiYor publishes the preprocessing and reproduction code under the [GNU GPL v3](LICENSE). The census and edit-comment code and the article order draw on Marcus Wölk's [cmix-neif-2.0](https://github.com/marwoelk/cmix-neif-2.0/tree/35d1957a5074db802fc134126afc77b76d931761) and its predecessors. The upstream headers, license and original notices are in `neif2-source.zip`. See [UPSTREAM-NOTICE.md](UPSTREAM-NOTICE.md) for the full upstream attribution, including the earlier article-order work.

Durilca and its dictionary are third-party components distributed through the benchmark website. The build uses their original binaries. The source license in this repository covers the preprocessing and reproduction code.

The compressed corpus preserves the first billion bytes of the March 3, 2006 English Wikipedia dump. Copyright belongs to the contributing authors, credited in the respective article histories at [English Wikipedia](https://en.wikipedia.org/). The corpus retains its original [GNU Free Documentation License](https://www.gnu.org/licenses/old-licenses/fdl-1.2.html). See the [benchmark dataset description](https://mattmahoney.net/dc/textdata.html).
