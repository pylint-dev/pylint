Releasing a pylint version
==========================

So, you want to release the ``X.Y.Z`` version of pylint ?

Releasing a major or minor version
----------------------------------

**Before releasing a major or minor version check if there are any
unreleased commits on the maintenance branch. If so, release a last
patch release first. See ``Releasing a patch version``.**

-  Write the ``Summary -- Release highlights`` in ``doc/whatsnew`` and
   upgrade the release date.
-  Install the release dependencies:
   ``pip3 install -e ".[testutils,spelling]" --group test --group dev``
   (see :ref:`contributor_install`). This pins the exact ``astroid`` version used by the
   CI (see the ``test-min`` dependency group in ``pyproject.toml``).
   Make sure this pinned version is the one installed before running
   ``tbump``: a different ``astroid`` produces different functional test
   output, which then gets committed into the release and breaks the CI.
-  Bump the version and release by using
   ``tbump X.Y.0 --no-push --no-tag``. (For example:
   ``tbump 2.4.0 --no-push --no-tag``)
-  Check the commit created with ``git show`` amend the commit if
   required.
-  Move the ``main`` branch up to a dev version. ``--only-patch`` changes the
   version in the files and skips the hooks, then ``bump_changelog.py`` creates
   the next ``whatsnew`` page:

.. code:: bash

   tbump X.Y+1.0-dev0 --only-patch --non-interactive
   python3 script/bump_changelog.py X.Y+1.0-dev0
   git commit -am "Upgrade the version to x.y+1.0-dev0 following x.y.0 release"

For example:

.. code:: bash

   tbump 2.5.0-dev0 --only-patch --non-interactive
   python3 script/bump_changelog.py 2.5.0-dev0
   git commit -am "Upgrade the version to 2.5.0-dev0 following 2.4.0 release"

- Push to a release branch
- Open a merge request with the two commits (no one can push directly
  on ``main``). Merge it with **rebase**, not squash: the release commit
  must stay a commit of its own so the tag can point to it.
-  After the merge, recover the merged commits on ``main`` and tag the
   first one (the version should be ``X.Y.Z``) as ``vX.Y.Z`` (For
   example: ``v2.4.0``)
-  Push the tag. Push this tag alone (``git push origin vX.Y.Z``), not
   ``git push --tags``, which also pushes every other local tag.
-  Release the version on GitHub with the same name as the tag and copy
   and paste ``release_notes.md``, written by ``tbump``, in the description.
   This triggers the PyPI release: publishing the GitHub release starts
   the upload, pushing the tag does not.
-  Create a ``maintenance/X.Y.x`` (For example: ``maintenance/2.4.x``
   from the ``v2.4.0`` tag.)
-  Upgrade the pattern for the protected branches in the settings under
   ``Branches`` / ``Branch protection rules``. (For example:
   ``maintenance/2.4*`` instead of ``maintenance/2.3*``.). There’s a lot
   of configuration done in these settings, do NOT recreate it from
   scratch.
-  Delete the ``maintenance/X.Y-1.x`` branch. (For example:
   ``maintenance/2.3.x``)
-  Select all the *closed* issues labelled ``backport maintenance/X.Y-1.x`` and
   label them ``backported``, then rename the
   ``backport maintenance/X.Y-1.x`` label to
   ``backport maintenance/X.Y.x`` (for example rename
   ``backport maintenance/2.3.x`` to ``backport maintenance/2.4.x``)
-  Close the current milestone and create the new ones (For example:
   close ``2.4.0``, create ``2.4.1`` and ``2.6.0``)
-  Hide and deactivate all the patch releases for the previous minor
   release on
   `readthedocs <https://readthedocs.org/projects/pylint/versions/>`__,
   except the last one. (For example: hide ``v2.4.0``, ``v2.4.1``,
   ``v2.4.2`` and keep only ``v2.4.3``)

Back-porting a fix from ``main`` to the maintenance branch
----------------------------------------------------------

Whenever a PR on ``main`` should be released in a patch release on the
current maintenance branch:

-  Label the PR with ``backport maintenance/X.Y-1.x``. (For example
   ``backport maintenance/2.3.x``)
-  Squash the PR before merging (alternatively rebase if there’s a
   single commit)
-  (If the automated cherry-pick has conflicts)

   -  Add a ``Needs backport`` label and do it manually.
   -  You might alternatively also:

      -  Cherry-pick the changes that create the conflict if it’s not a
         new feature before doing the original PR cherry-pick manually.
      -  Decide to wait for the next minor to release the PR
      -  In any case upgrade the milestones in the original PR and newly
         cherry-picked PR to match reality.

-  Release a patch version

Releasing a patch version
-------------------------

We release patch versions when a crash or a bug is fixed on the main
branch and has been cherry-picked on the maintenance branch.

-  Install the release dependencies:
   ``pip3 install -e ".[testutils,spelling]" --group test --group dev``
   (see :ref:`contributor_install`). This pins the exact ``astroid`` version used by the
   CI (see the ``test-min`` dependency group in ``pyproject.toml``).
   Make sure this pinned version is the one installed before running
   ``tbump``: a different ``astroid`` produces different functional test
   output, which then gets committed into the release and breaks the CI.
-  Check that every commit since the last release has a news fragment.
   ``towncrier`` silently leaves out a commit without one, for example a
   security fix merged from the private fork of a GitHub security advisory.
   Add the missing fragment (use the ``security`` type for a security fix;
   with no issue number, name it after the pull request that adds it):

   .. code:: bash

      git log --oneline vX.Y-1.Z-1..origin/maintenance/X.Y-1.x

-  Bump the version and release by using
   ``tbump X.Y-1.Z --no-push --no-tag``.
   (For example: ``tbump 2.3.5 --no-push --no-tag``)
-  Check the result visually with ``git show``.
-  Open a merge request of ``release-branch-X.Y-1.Z`` in ``maintenance/X.Y-1.x``
   (For example: ``release-branch-2.3.5`` in ``maintenance/2.3.x``) to
   run the CI tests for this branch.
-  The release date in ``doc/whatsnew`` is the day ``tbump`` ran. If the
   merge request waits a few days, update the date by amending the release
   commit, not by adding a second commit.
-  Squash and merge, then create the tag on the merged commit of
   ``maintenance/X.Y-1.x``, and push this tag alone:

   .. code:: bash

      git fetch origin
      git tag -a vX.Y-1.Z -m vX.Y-1.Z origin/maintenance/X.Y-1.x
      git push origin vX.Y-1.Z
-  Release the version on GitHub with the same name as the tag and copy
   and paste ``release_notes.md``, written by ``tbump``, in the description.
   This triggers the PyPI release.
-  Merge the ``maintenance/X.Y.x`` branch on the main branch. The main
   branch should have the changelog for ``X.Y-1.Z+1`` (For example
   ``v2.3.6``). This merge is required so ``pre-commit autoupdate``
   works for pylint. Remove the news fragments the patch release already
   consumed as part of the merge, otherwise git keeps main's copy and the
   next minor release lists these fixes a second time:

   .. code:: bash

      git merge --no-commit origin/maintenance/X.Y.x
      # Fragments deleted on the maintenance branch since the last merge
      git log --diff-filter=D --name-only --format= HEAD..MERGE_HEAD -- doc/whatsnew/fragments \
          | xargs -r git rm -q --ignore-unmatch
      git commit

-  The merge conflicts in the same places every time: ``pylint/__pkginfo__.py``,
   ``tbump.toml`` and ``towncrier.toml`` (keep the dev version of ``main``),
   and sometimes a test file that changed on ``main`` only (keep the version
   of ``main``). Once resolved, the merge should only add the changelog of the
   patch release and remove the fragments it consumed.
-  Open the merge request with the milestone of the released version, and
   merge it with a **merge commit**, never squash: a squash loses the link
   to the maintenance branch, and the next merge conflicts again on
   everything.
-  Close the current milestone and create the new one (For example:
   close ``2.3.5``, create ``2.3.6``)

Releasing a beta version
------------------------

A beta (``X.Y.0b0``, ``X.Y.0b1``...) is released from ``main`` like a minor
version, with two differences:

-  The fragments stay: they are consumed by the final ``X.Y.0`` release.
   Bump the version with ``tbump X.Y.0bN --only-patch --non-interactive``,
   then update the contributors list with ``python3 script/create_contributor_list.py``.
-  The next dev version is ``X.Y.0bN+1-dev0`` (For example ``2.4.0b1-dev0``
   after ``2.4.0b0``), not ``X.Y.0-dev0``: version ordering puts
   ``2.4.0-dev0`` *before* ``2.4.0b0``.
-  Publish the GitHub release as a pre-release (``gh release create --prerelease``).

Common problems
---------------

-  ``tbump`` hooks call ``python3``, ``pylint``, ``towncrier`` and ``tox`` by name:
   activate the virtual environment that has the release dependencies before
   running it. The whole run takes several minutes.
-  If ``tox -e docs`` fails on message pages that do not exist on this branch,
   they were generated on another branch. Remove the untracked generated
   files, then run it again: ``git clean -fdX doc/user_guide/messages``.
-  If ``create_contributor_list.py`` fails, add or fix an alias in
   ``script/.contributors_aliases.json``. When it says that a contributor
   already exists in another section of ``CONTRIBUTORS.txt``, reuse the name
   already written there. Check the diff of ``CONTRIBUTORS.txt``: the same
   person with two names, or with two emails, needs an alias. Names are
   matched on their beginning, so a new contributor whose name starts like an
   existing one can be merged into the wrong line.
-  To add a fragment after ``tbump`` already ran: restore the consumed
   fragments and the ``whatsnew`` page from the commit before the release,
   add the new fragment, and build the changelog again:

   .. code:: bash

      git checkout HEAD~1 -- doc/whatsnew/fragments doc/whatsnew/X/X.Y/index.rst
      # Add the new fragment, then:
      towncrier build --yes --version X.Y.Z --date YYYY-MM-DD

-  If a patch release was not merged back into ``main`` before the next
   minor release, copy its changelog section into the ``whatsnew`` page of
   ``main`` and delete the fragments it consumed, in a commit of its own,
   before running ``tbump``.
-  If the PyPI upload fails, do not move or reuse the tag: fix the problem
   and release the next patch version. Its GitHub release notes should also
   contain the changelog of the version that never reached PyPI.

Milestone handling
------------------

We move issues that were not done to the next milestone and block
releases only if there are any open issues labelled as ``blocker``.
