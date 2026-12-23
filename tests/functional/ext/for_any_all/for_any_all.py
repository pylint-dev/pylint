"""Functional test"""
# pylint: disable=missing-function-docstring, invalid-name

def any_even(items):
    """Return True if the list contains any even numbers"""
    for item in items: # [consider-using-any-or-all]
        if item % 2 == 0:
            return True
    return False

def all_even(items):
    """Return True if the list contains all even numbers"""
    for item in items: # [consider-using-any-or-all]
        if not item % 2 == 0:
            return False
    return True

def any_uneven(items):
    """Return True if the list contains any uneven numbers"""
    for item in items: # [consider-using-any-or-all]
        if not item % 2 == 0:
            return True
    return False

def all_uneven(items):
    """Return True if the list contains all uneven numbers"""
    for item in items: # [consider-using-any-or-all]
        if item % 2 == 0:
            return False
    return True

def is_from_string(item):
    """Return True if one of parents of item is a string"""
    for parent in item.parents(): # [consider-using-any-or-all]
        if isinstance(parent, str):
            return True
    return False

def is_not_from_string(item):
    """Return True if one of parents of item isn't a string"""
    for parent in item.parents(): # [consider-using-any-or-all]
        if not isinstance(parent, str):
            return True
    return False

def nested_check(items):
    """Tests that for loops at deeper levels are picked up"""
    if items and len(items) > 5:
        print(items)
        for item in items: # [consider-using-any-or-all]
            if item in (1, 2, 3):
                return False
        return True
    print(items)
    return items[3] > 5

def words_contains_word(words):
    """Return whether words contains 'word'"""
    for word in words: # [consider-using-any-or-all]
        if word == "word":
            return True
    return False

def complicated_condition_check(items):
    """Case where we expect not any statement with a more complicated condition"""
    for item in items: # [consider-using-any-or-all]
        if item % 2 == 0 and (item % 3 == 0 or item > 15):
            return False
    return True

def is_from_decorator1(node):
    """Case where we expect a particularly long message to be emitted."""
    for ancestor in node: # [consider-using-any-or-all]
        if (
            ancestor.name in ("Exception", "BaseException")
            and ancestor.root().name == "Exception"
        ):
            return True
    return False

def is_from_decorator2(items):
    """Case where we expect an all statement because of negation in the condition"""
    for item in items: # [consider-using-any-or-all]
        if not(item % 2 == 0 and (item % 3 == 0 or item > 15)):
            return False
    return True

def is_from_decorator3(node):
    """Case where we expect a not all statement because of negation in the condition"""
    for ancestor in node: # [consider-using-any-or-all]
        if not (
            ancestor.name in ("Exception", "BaseException")
            and ancestor.root().name == "Exception"
        ):
            return True
    return False

def no_suggestion_if_not_if():
    """Do not emit if the for loop does not have the pattern we are looking for"""
    for val in range(1):
        var = val
        return var

def no_suggestion_if_not_bool(item):
    """Do not emit if the if-statement does not return a bool"""
    for parent in item.parents():
        if isinstance(parent, str):
            return "True"
    return "False"

def print_items(items):
    """Do not emit if there is no If condition in the for loop."""
    for item in items:
        print(item)
    return True

def print_items2(items):
    """Do not emit if anything besides a boolean is returned."""
    for item in items:
        return item
    return True

def print_items3(items):
    """Do not emit if anything besides a boolean is returned."""
    for _ in items:
        return False
    return items

def print_items4(items):
    """Do not emit if there is more logic which can cause side effects
    or become less readable in a list comprehension.
    """
    for item in items:
        if isinstance(item, str):
            print(item)
            return False
    return True

def is_from_decorator(node):
    """Do not emit if the if has an else condition. Generally implies more complicated logic."""
    for parent in node.node_ancestors():
        if isinstance(parent, str): # pylint: disable=no-else-return
            return True
        else:
            if parent in parent.selected_annotations:
                return False
            return False

def optimized_any_with_break(split_lines, max_chars):
    """False negative found in https://github.com/pylint-dev/pylint/pull/7697"""
    potential_line_length_warning = False
    for line in split_lines:  # [consider-using-any-or-all]
        if len(line) > max_chars:
            potential_line_length_warning = True
            break
    return potential_line_length_warning

def optimized_any_without_break(split_lines, max_chars):
    potential_line_length_warning = False
    for line in split_lines:  # [consider-using-any-or-all]
        if len(line) > max_chars:
            potential_line_length_warning = True
    return potential_line_length_warning

def print_line_without_break(split_lines, max_chars):
    potential_line_length_warning = False
    for line in split_lines:
        print(line)
        if len(line) > max_chars:
            potential_line_length_warning = True
    return potential_line_length_warning

def print_line_without_reassign(split_lines, max_chars):
    potential_line_length_warning = False
    for line in split_lines:
        if len(line) > max_chars:
            print(line)
    return potential_line_length_warning

def multiple_flags(split_lines, max_chars):
    potential_line_length_warning = False
    for line in split_lines:
        if len(line) > max_chars:
            num = 1
            print(num)
            potential_line_length_warning = True
    return potential_line_length_warning

s = ["hi", "hello", "goodbye", None]

flag = True
for i, elem in enumerate(s):
    if elem is None:
        continue
    cnt_s = cnt_t = 0
    for j in range(i, len(s)):
        if s[j] == elem:
            cnt_s += 1
            s[j] = None
            Flag = False

def with_elif(split_lines, max_chars):
    """
    Do not raise consider-using-any-or-all because the intent in this code
    is to iterate over all the lines (not short-circuit) and see what
    the last value would be.
    """
    last_longest_line = False
    for line in split_lines:
        if len(line) > max_chars:
            last_longest_line = True
        elif len(line) == max_chars:
            last_longest_line = False
    return last_longest_line

def first_even(items):
    """Return first even number"""
    for item in items:
        if item % 2 == 0:
            return item
    return None

def even(items):
    for item in items:
        if item % 2 == 0:
            return True
    return None

def iterate_leaves(leaves, current_node):
    results = []

    current_node.was_checked = True
    for leaf in leaves:
        if isinstance(leaf, bool):
            current_node.was_checked = False
        else:
            results.append(leaf)
    return results

def all_short_lines(split_lines, max_chars):
    all_short = True
    for line in split_lines:  # [consider-using-any-or-all]
        if len(line) > max_chars:
            all_short = False
    return all_short

def any_short_line(split_lines, max_chars):
    found = False
    for line in split_lines:  # [consider-using-any-or-all]
        if not len(line) > max_chars:
            found = True
    return found

def all_long_lines(split_lines, max_chars):
    all_long = True
    for line in split_lines:  # [consider-using-any-or-all]
        if not len(line) > max_chars:
            all_long = False
    return all_long

def reassigned_to_same_bool(split_lines, max_chars):
    """The loop always returns False, it can't be rewritten with any()"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:
            found = False
    return found

def reassigned_to_non_bool(split_lines, max_chars):
    """The loop returns the last long line, not a boolean"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:
            found = line
    return found

def returns_true_in_and_after_loop(items):
    """The function always returns True, it can't be rewritten with any()"""
    for x in items:
        if x > 1:
            return True
    return True

def returns_false_in_and_after_loop(items):
    """The function always returns False, it can't be rewritten with any()"""
    for x in items:
        if x > 1:
            return False
    return False

def reset_in_else(split_lines, max_chars):
    """Returns whether the last line is long, any() is not equivalent"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:  # pylint: disable=simplifiable-if-statement
            found = True
        else:
            found = False
    return found

def flag_assigned_twice(split_lines, max_chars):
    """Always returns False"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:
            found = True
            found = False
    return found

def for_else_clause(split_lines, max_chars):
    """The else clause of the loop would be lost"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:
            found = True
    else:  # pylint: disable=useless-else-on-loop
        print("Checked every line")
    return found

def for_else_clause_with_return(split_lines, max_chars):
    """The else clause of the loop would be lost"""
    for line in split_lines:
        if len(line) > max_chars:
            return True
    else:  # pylint: disable=useless-else-on-loop
        print("Checked every line")
    return False

def side_effect_in_if(split_lines, max_chars):
    """The print would be lost"""
    found = False
    for line in split_lines:
        if len(line) > max_chars:
            found = True
            print(line)
    return found

def nested_if(split_lines, max_chars):
    for line in split_lines:
        if len(line) > max_chars:
            if line.startswith("#"):
                return True
    return False

def flag_is_an_attribute(holder, split_lines, max_chars):
    holder.found = False
    for line in split_lines:
        if len(line) > max_chars:
            holder.found = True
    return holder.found


async def is_ready(item):
    """Return whether the item is ready."""
    return item > 1


async def no_suggestion_if_test_awaits(items):
    """Do not emit when the condition awaits; any() would receive an async generator."""
    for item in items:
        if await is_ready(item):
            return True
    return False


async def no_suggestion_if_nested_condition_awaits(items):
    """Do not emit when part of the condition awaits."""
    for item in items:
        if await is_ready(item) and item:
            return True
    return False


async def no_suggestion_if_flag_test_awaits(items):
    """Do not emit for the flag form when the condition awaits."""
    found = False
    for item in items:
        if await is_ready(item):
            found = True
            break
    return found
