cd /f/nogodsnomasters/srv/state/content/checkouts/17/nodus/claude__python-row-order
for r in "$@"; do echo "== $r"; bash /f/scratch/python-rows/rb.sh F:/scratch/python-rows/bytes/$r.pyabi --turing=F:/nogodsnomasters/srv/state/content/checkouts/17/turing/python-rows-compiled --repo=$(pwd -W) --again 2>&1 | grep -v "^DEBUG" | tail -24 | cut -c1-900; done
