# SPDX-FileCopyrightText: 2026 Tolga Dalman
# SPDX-FileContributor: Tolga Dalman
#
# SPDX-License-Identifier: MIT

from pathlib import Path
from typing import List

import jinja2


# Templates of the profile (and of the profiles it imports) take precedence
# over the templates of rbbuild
def template_search_path(template_paths: List[str], builtin: Path) -> List[Path]:
    return [Path(p) for p in template_paths or []] + [Path(builtin)]


def template_environment(search_path: List[Path]) -> jinja2.Environment:
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(search_path),
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
    )
