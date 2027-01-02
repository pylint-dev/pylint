Added ``BaseChecker.add_message_at_location``, to add a message at an explicit
location instead of the location of a node. It takes the ``module`` and ``filepath``
the message is reported in, which ``add_message`` cannot set, for a message that
belongs to another module than the one being checked, like ``duplicate-code``.

Refs #10894
