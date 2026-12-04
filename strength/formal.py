"""Formal review publication entry points with independent public and personal registries."""
from .formal_private import render as render_private


def render_public(folder,*,output=None,subjects=None,bands='current'):
    from .public_reviews import render
    return render(folder,output=output,subjects=subjects,bands=bands)
