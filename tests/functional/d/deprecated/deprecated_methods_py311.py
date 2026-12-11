"""Test unittest functions deprecated in Python 3.11 and removed in Python 3.13."""
import os
import unittest


class MyTest(unittest.TestCase):
    """A test case to load."""


unittest.makeSuite(MyTest)  # [deprecated-method]
unittest.findTestCases(os)  # [deprecated-method]
unittest.getTestCaseNames(MyTest, "test")  # [deprecated-method]
unittest.TestLoader().loadTestsFromTestCase(MyTest)
unittest.TestLoader().getTestCaseNames(MyTest)
