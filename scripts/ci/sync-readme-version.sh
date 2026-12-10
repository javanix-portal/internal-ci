#!/bin/sh
# The one definition of "the version in a README example is the current one". The example line holds a literal prefix
# followed by a version, e.g. `com.javanix.portal:identity:` + `0.1.0`, or `    version: ` + `0.3.1` in a Chart.yaml sample.
#
#   sync-readme-version.sh sync  <file> <prefix> <version>   rewrite the version after every occurrence of the prefix
#   sync-readme-version.sh check <file> <prefix> <version>   warn (::warning::, exit 0) when an example is not <version>
#
# Used by the reusable workflow readme-version.yml (opens the pull request after a release) and by the CI of the shared
# repositories (the warning when an example fell behind). A prefix that does not occur in the file is an error: the
# example was renamed and the workflow's input is stale.
set -eu

cmd=${1:?usage: sync-readme-version.sh sync|check <file> <prefix> <version>}
file=${2:?usage: sync-readme-version.sh sync|check <file> <prefix> <version>}
prefix=${3:?usage: sync-readme-version.sh sync|check <file> <prefix> <version>}
version=${4:?usage: sync-readme-version.sh sync|check <file> <prefix> <version>}

[ -f "$file" ] || { echo "error: $file not found" >&2; exit 1; }
printf '%s' "$version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || { echo "error: '$version' is not X.Y.Z" >&2; exit 1; }

export PREFIX=$prefix VERSION=$version
semver='[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.]+)?'

if ! PREFIX=$prefix perl -ne 'BEGIN{$p=$ENV{PREFIX}} $f=1 if index($_,$p)>=0; END{exit($f?0:1)}' "$file"; then
  echo "error: '$prefix' does not occur in $file" >&2
  exit 1
fi

case $cmd in
  sync)
    perl -i -pe 'BEGIN{$p=quotemeta($ENV{PREFIX}); $v=$ENV{VERSION}} s/($p)[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.]+)?/$1$v/g' "$file"
    ;;
  check)
    stale=$(perl -ne 'BEGIN{$p=quotemeta($ENV{PREFIX}); $v=$ENV{VERSION}} while (/$p([0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.]+)?)/g) { print "$1\n" if $1 ne $v }' "$file" | sort -u | tr '\n' ' ')
    if [ -n "$stale" ]; then
      echo "::warning file=$file::the example '$prefix' shows ${stale% } but the current version is $version"
    fi
    ;;
  *) echo "usage: sync-readme-version.sh sync|check <file> <prefix> <version>" >&2; exit 1 ;;
esac
