# pylint: disable=missing-module-docstring,expression-not-assigned

print("demo"),  # [trailing-comma-tuple]
DEMO = True
print("demo"),  # [trailing-comma-tuple]

# A trailing comma in a deletion target list does not create a tuple.
del DEMO,

OTHER = True
del OTHER; print("demo"),  # [multiple-statements, trailing-comma-tuple]
