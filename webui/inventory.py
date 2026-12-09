"""Inventory rules shared by persistence and gameplay; no client-supplied quantities."""
from copy import deepcopy

CAPACITY = 24
STACK_LIMIT = 99
GROWTH_SECONDS = 60
ITEMS = {
    "turnip_seed": {"name": "芜菁种子", "category": "seeds", "description": "播种在开垦后的土地上，浇水后 60 秒成熟。"},
    "turnip": {"name": "芜菁", "category": "crops", "description": "刚从田里收获的新鲜芜菁，先好好收进背包。"},
    "wheat_seed": {"name": "小麦种子", "category": "seeds", "description": "播种在开垦后的土地上，浇水后 60 秒成熟。"},
    "wheat": {"name": "小麦", "category": "crops", "description": "一束带穗小麦。放入脱粒机可得到小麦种子和麦秆，也可以留作食物材料。"},
    "flour": {"name": "面粉", "category": "materials", "description": "小麦种子磨成的细粉，在案板上可制成面团。"},
    "dough": {"name": "面团", "category": "materials", "description": "在案板上揉好的面团，放进烤炉可烤成面包。"},
    "bread": {"name": "面包", "category": "food", "description": "用面团烤出的金黄面包，先收进背包，留作食物。"},
    "straw": {"name": "麦秆", "category": "materials", "description": "小麦脱粒后留下的干燥茎秆，先收好，留作今后的农场材料。"},
    "wood": {"name": "木材", "category": "materials", "description": "结实的木材，留作今后的建造材料。"},
    "stone": {"name": "石头", "category": "materials", "description": "从农场收集的石料，留作今后的建造材料。"},
}


class InventoryError(ValueError):
    pass


def starter_slots():
    return [
        {"itemId": "turnip_seed", "quantity": 12},
        {"itemId": "wheat_seed", "quantity": 6},
        {"itemId": "wood", "quantity": 24},
        {"itemId": "stone", "quantity": 16},
    ] + [None] * (CAPACITY - 4)


def change_item(slots, item_id, delta):
    """Return a changed copy, or fail without consuming items or partial insertion."""
    if item_id not in ITEMS or type(delta) is not int or delta == 0:
        raise InventoryError("无效的物品操作")
    result = deepcopy(slots)
    if delta < 0:
        if sum(slot["quantity"] for slot in result if slot and slot["itemId"] == item_id) < -delta:
            raise InventoryError(f"{ITEMS[item_id]['name']}不足")
        remaining = -delta
        for index, slot in enumerate(result):
            if slot and slot["itemId"] == item_id:
                used = min(remaining, slot["quantity"])
                slot["quantity"] -= used
                remaining -= used
                if not slot["quantity"]:
                    result[index] = None
                if not remaining:
                    break
    else:
        remaining = delta
        for slot in result:
            if slot and slot["itemId"] == item_id:
                added = min(remaining, STACK_LIMIT - slot["quantity"])
                slot["quantity"] += added
                remaining -= added
        for index, slot in enumerate(result):
            if slot is None and remaining:
                added = min(remaining, STACK_LIMIT)
                result[index] = {"itemId": item_id, "quantity": added}
                remaining -= added
        if remaining:
            raise InventoryError("背包已满，请先整理背包")
    return result


def sort_slots(slots):
    totals = {}
    for slot in slots:
        if slot:
            totals[slot["itemId"]] = totals.get(slot["itemId"], 0) + slot["quantity"]
    result = [None] * CAPACITY
    for item_id in ITEMS:
        if totals.get(item_id):
            result = change_item(result, item_id, totals[item_id])
    return result


def inventory_state(slots):
    return {"capacity": CAPACITY, "stackLimit": STACK_LIMIT, "slots": slots, "items": ITEMS}


def change_items(slots, changes):
    """Plan an entire exchange on copies; a failed output never consumes input."""
    result = slots
    for item_id, delta in changes:
        result = change_item(result, item_id, delta)
    return result
