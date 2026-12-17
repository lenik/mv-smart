# bash completion for mv-smart

_mv-smart()
{
	local cur prev words cword
	_init_completion || return

	if [[ $cur == -* ]]; then
		COMPREPLY=($(compgen -W \
			'-t --target-directory -n --dry-run -f --force -v --verbose -q --quiet \
			--backends --no-cursor --no-windsurf --no-devin --detect-only \
			--help --version' -- "$cur"))
		return
	fi

	_filedir
}

complete -F _mv-smart mv-smart
