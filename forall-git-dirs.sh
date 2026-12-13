#!/usr/bin/env bash
# Given a directory, call a given command in bash on all its git subdirectories recursively
# or down to a given number of directory levels.
#
# For usage type: $0 --help
#
# author: andreasl

script_name="${0##*/}"
IFS= read -r -d '' script_description <<HELP_EOF
Usage:

  ${script_name} [-q|--quiet] [-d|--depth <number>] [-p|--path <path>] [<path>] [-- <command>]

Arguments:

  <path>
      Directory to search in, same as -p|--path.

Options:

  -q, --quiet
      Do not print the repository path before running <command>.
  -d <number>, --depth <number>
      Pass at most <number> directory levels to \`find\` when searching for .git
      entries. Default: unlimited. Since .git sits one level below its
      repository, \`-d 2\` finds the repositories directly inside <path>,
      \`-d 3\` also those one level below, and \`-d 1\` only matches when <path>
      itself is a repository.
  -p <path>, --path <path>
      Directory to search in. Default: the current directory (\`.\`).
  -h, --help
      Print this help and exit.
  -- <command>
      Run <command> with bash in the top-level directory of each found
      repository. Everything after \`--\` is passed verbatim to that shell.
      Without \`--\` no command runs and only the found paths are printed.

Examples:

  ${script_name}                      # list the found git repositories
  ${script_name} -d 2 -- ls           # list the found repos and call \`ls\` in the repos directly inside the current dir
  ${script_name} -d 3 -- ls           # same, but include the repos one level below the current dir
  ${script_name} -q -d 3 -- ls        # same, but do not print the found git repositories
  ${script_name} -p path/to/dir -- ls # call \`ls\` from all git repos below the given path
  ${script_name} path/to/dir -- ls    # same via the positional <path>
  ${script_name} -q -- realpath .     # print the paths of all git repos below the current path
  ${script_name} -- echo '\$PWD'       # print each repository's path via the per-repo shell
  ${script_name} -h                   # print the usage message
  ${script_name} --help               # print the usage message

Note:

  A repository is a directory that contains a .git entry, so submodules and
  worktrees are found as well. If a path is given more than once, the last
  value wins. Unknown options are silently ignored.
  If you want to use subshell-related variables, like e.g. \$PWD, wrap them into
  single quotation marks '' so that they are not expanded immediately.
HELP_EOF

use_maxdepth=false
search_dir='.'

while [ $# -gt 0 ]; do
    key="$1"
    case $key in
    -q | --quiet)
        quiet="True"
        ;;
    -d | --depth)
        use_maxdepth=true
        depth="${2}"
        shift # past argument
        ;;
    -p | --path)
        search_dir="${2}"
        shift # past argument
        ;;
    --)
        shift # past argument
        command="$*"
        break
        ;;
    -h | --help)
        printf -- "$script_description"
        exit 0
        ;;
    -*) # unknown option
        ;;
    *) # positional path
        search_dir="$key"
        ;;
    esac
    shift # past argument or value
done

function_called_by_find() {
    [ -n "$quiet" ] || printf "\e[1m${PWD}\e[0m\n"
    eval "$command"
}

# export the function and the command, since the subshell you open below in find
# should know about the function and the command
export -f function_called_by_find
export quiet
export command

if [ "$use_maxdepth" == "true" ]; then
    find "$search_dir" -maxdepth "$depth" -type d -iname "*.git" -execdir \
        bash -c "function_called_by_find ;" \;
else
    find "$search_dir" -type d -iname "*.git" -execdir \
        bash -c "function_called_by_find ;" \;
fi
