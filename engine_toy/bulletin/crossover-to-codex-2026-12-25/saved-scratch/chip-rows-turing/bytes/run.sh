# run.sh kept sixth ...: the small bytes rows, one after another. Set TURING and NODUS to your own checkouts to test changes there.
H=$(cd "$(dirname "$0")" && pwd -W)
for r in "$@"; do echo "== $r"; bash "$H/../rb.sh" "$H/$r.pyabi" --turing="${TURING:-C:/dev/Powershell/turing}" --repo="${NODUS:-C:/dev/Powershell/nodus}" --again 2>&1 | grep -v "^DEBUG" | tail -24 | cut -c1-900; done
