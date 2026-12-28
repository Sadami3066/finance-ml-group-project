"""Annual disclosure snapshots kept outside the public checkout."""

from Code import sources

FIELDS = sources.FIELDS + ",YSTZ,XSMLL,MGJYXJJE,BPS"


def fetch():
    sources.FIELDS = FIELDS
    sources.RAW = sources.RAW / "extension"
    for y in range(2014, 2025):
        print(y, len(sources.annual(y, online=True)), flush=True)


if __name__ == "__main__":
    fetch()
