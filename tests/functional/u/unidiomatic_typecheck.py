"""Warnings for using type(x) == Y or type(x) is Y instead of isinstance(x, Y)."""
# pylint: disable=missing-docstring,expression-not-assigned,redefined-builtin,invalid-name,unnecessary-lambda-assignment,use-dict-literal

def simple_positives():
    type(42) is int # [unidiomatic-typecheck]
    type(42) is not int # [unidiomatic-typecheck]
    type(42) == int # [comparison-with-callable,unidiomatic-typecheck]
    type(42) != int # [comparison-with-callable,unidiomatic-typecheck]
    int is type(42) # [unidiomatic-typecheck]
    int is not type(42) # [unidiomatic-typecheck]
    int == type(42) # [comparison-with-callable,unidiomatic-typecheck]
    int != type(42) # [comparison-with-callable,unidiomatic-typecheck]

def simple_inference_positives():
    alias = type
    alias(42) is int # [unidiomatic-typecheck]
    alias(42) is not int # [unidiomatic-typecheck]
    alias(42) == int # [comparison-with-callable,unidiomatic-typecheck]
    alias(42) != int # [comparison-with-callable,unidiomatic-typecheck]

def type_creation_negatives():
    type('Q', (object,), dict(a=1)) is int
    type('Q', (object,), dict(a=1)) is not int
    type('Q', (object,), dict(a=1)) == int  # [comparison-with-callable]
    type('Q', (object,), dict(a=1)) != int  # [comparison-with-callable]

def invalid_type_call_negatives(**kwargs):
    type(bad=7) is int
    type(bad=7) is not int
    type(bad=7) == int  # [comparison-with-callable]
    type(bad=7) != int  # [comparison-with-callable]
    type(bad=7) in [int]
    type(bad=7) not in [int]
    type('bad', 7) is int
    type('bad', 7) is not int
    type('bad', 7) == int  # [comparison-with-callable]
    type('bad', 7) != int  # [comparison-with-callable]
    type('bad', 7) in [int]
    type('bad', 7) not in [int]
    type(**kwargs) is int
    type(**kwargs) is not int
    type(**kwargs) == int  # [comparison-with-callable]
    type(**kwargs) != int  # [comparison-with-callable]
    type(**kwargs) in [int]
    type(**kwargs) not in [int]

def local_var_shadowing_inference_negatives():
    type = lambda dummy: 7
    type(42) is int
    type(42) is not int
    type(42) == int  # [comparison-with-callable]
    type(42) != int  # [comparison-with-callable]
    type(42) in [int]
    type(42) not in [int]

def parameter_shadowing_inference_negatives(type):
    type(42) is int
    type(42) is not int
    type(42) == int  # [comparison-with-callable]
    type(42) != int  # [comparison-with-callable]
    type(42) in [int]
    type(42) not in [int]


def deliberate_subclass_check_negatives(a, b):
    type(42) is type(b)
    type(42) is not type(b)
    type(42) == type(b)
    type(42) != type(b)
    type(a) is type(b)
    type(a) is not type(b)
    type(a) == type(b)
    type(a) != type(b)


def type_of_literals_positives(a):
    type(a) is type([])  # [unidiomatic-typecheck]
    type(a) is not type([])  # [unidiomatic-typecheck]
    type(a) is type({})  # [unidiomatic-typecheck]
    type(a) is not type({})  # [unidiomatic-typecheck]
    type(a) is type("")  # [unidiomatic-typecheck]
    type(a) is not type("")  # [unidiomatic-typecheck]
    type(a) == type([])  # [unidiomatic-typecheck]
    type(a) != type([])  # [unidiomatic-typecheck]
    type(a) == type({})  # [unidiomatic-typecheck]
    type(a) != type({})  # [unidiomatic-typecheck]
    type(a) == type("")  # [unidiomatic-typecheck]
    type(a) != type("")  # [unidiomatic-typecheck]
