The list of messages of a ``# pylint: disable=``, ``# pylint: disable-next=`` or
``# pylint: enable=`` comment can now continue on the following lines, in comments that
start with ``# pylint:`` and hold only messages. For example, after
``# pylint: disable-next=too-many-arguments,`` the next line can be
``# pylint: too-many-branches,too-many-statements``.

Closes #5258
