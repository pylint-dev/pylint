Adding a member to an enum can leave an existing ``match`` statement
incomplete. In the example above, ``notify(Status.FAILED)`` silently does
nothing. Listing each member explicitly lets Pylint flag new omissions
when the enum changes.

If the same action applies to several members, group them with ``|``.
Use a final ``case _:`` when you intend to handle all remaining values
together.

The checker follows a parameter annotated with a single enum. It handles
member patterns, including alternatives (``|``) and captures (``as``). Aliases
count as the same member. It skips guarded cases, flags, and patterns it
cannot resolve.

For a reliable list of members, use literal values or use ``auto()``
consistently. The checker skips complex enum definitions, including
decorated classes or methods, custom constructors, and members or
methods whose names start with an underscore.
