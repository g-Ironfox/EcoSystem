"""Inventory rules shared by persistence and gameplay; validate quantities on the server."""
from copy import deepcopy

CAPACITY = 24
STORAGE_CAPACITY = 192
STACK_LIMIT = 99
GROWTH_SECONDS = 60
ITEMS = {
    "hoe": {"name": "锄头", "category": "tools", "description": "用于开垦土地。放入任意快捷格后，对准地块使用，不消耗数量。", "plotAction": "hoe", "hint": "点击地块或按空格开垦"},
    "water": {"name": "浇水壶", "category": "tools", "description": "用于浇灌耕地。放入任意快捷格后，对准地块使用，不消耗数量。", "plotAction": "water", "hint": "点击地块或按空格浇水"},
    "scythe": {"name": "镰刀", "category": "tools", "description": "用于收获成熟作物。放入任意快捷格后，对准成熟作物使用，不消耗数量。", "plotAction": "harvest", "hint": "点击成熟作物或按空格，用镰刀收获"},
    "turnip_seed": {"name": "芜菁种子", "category": "seeds", "plotAction": "seed", "hint": "点击耕地播种 · 对准机器长按加工", "description": "播种在开垦后的土地上，浇水后 60 秒成熟。"},
    "turnip": {"name": "芜菁", "category": "crops", "description": "刚从田里收获的新鲜芜菁，先好好收进背包。"},
    "wheat_seed": {"name": "小麦种子", "category": "seeds", "plotAction": "seed", "hint": "点击耕地播种 · 对准机器长按加工", "description": "播种在开垦后的土地上，浇水后 60 秒成熟。"},
    "wheat": {"name": "小麦", "category": "crops", "description": "一束带穗小麦。放入脱粒机可得到小麦种子和麦秆，也可以留作食物材料。"},
    "flour": {"name": "面粉", "category": "materials", "description": "小麦种子磨成的细粉，在案板上可制成面团。"},
    "dough": {"name": "面团", "category": "materials", "description": "在案板上揉好的面团，放进烤炉可烤成面包。"},
    "bread": {"name": "面包", "category": "food", "edible": True, "satietyRestore": 35, "hint": "按空格吃一个面包 · 也可在背包中进食", "description": "用面团烤出的金黄面包。能填饱肚子，在背包里点击进食，或拿在手上按空格。"},
    "straw": {"name": "麦秆", "category": "materials", "description": "小麦脱粒后留下的干燥茎秆，先收好，留作今后的农场材料。"},
    "wood": {"name": "木材", "category": "materials", "description": "结实的木材，留作今后的建造材料。"},
    "stone": {"name": "石头", "category": "materials", "description": "从农场收集的石料，留作今后的建造材料。"},
}


STARTER_TOOLS = ("hoe", "water", "scythe")


class InventoryError(ValueError):
    pass


def starter_slots():
    return [
        {"itemId": "turnip_seed", "quantity": 12},
        {"itemId": "wheat_seed", "quantity": 6},
        {"itemId": "wood", "quantity": 24},
        {"itemId": "stone", "quantity": 16},
    ] + [{"itemId": item_id, "quantity": 1} for item_id in STARTER_TOOLS] + [None] * (CAPACITY - 7)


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



def transfer_stack(source, destination, slot_index, item_id, quantity):
    """Move exactly the observed source stack; never fall back to another stack."""
    if type(slot_index) is not int or not 0 <= slot_index < len(source):
        raise InventoryError("无效的物品格，请重新打开箱子")
    if item_id not in ITEMS or type(quantity) is not int or not 1 <= quantity <= STACK_LIMIT:
        raise InventoryError("无效的物品操作")
    slot = source[slot_index]
    if not slot or slot["itemId"] != item_id or slot["quantity"] != quantity:
        raise InventoryError("这个格子的物品已变化，请按最新内容重试")
    # Plan insertion first so capacity failure leaves both containers untouched.
    target = change_item(destination, item_id, quantity)
    origin = deepcopy(source)
    origin[slot_index] = None
    return origin, target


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


def storage_state(slots):
    return {"capacity": STORAGE_CAPACITY, "stackLimit": STACK_LIMIT, "slots": slots, "items": ITEMS}


def change_items(slots, changes):
    """Plan an entire exchange on copies; a failed output never consumes input."""
    result = slots
    for item_id, delta in changes:
        result = change_item(result, item_id, delta)
    return result


def grant_legacy_tools(slots):
    """One-time grant planned atomically: a full backpack retains every existing item."""
    missing = [item_id for item_id in STARTER_TOOLS if not any(slot and slot["itemId"] == item_id for slot in slots)]
    try:
        return change_items(slots, [(item_id, 1) for item_id in missing]), []
    except InventoryError:
        return slots, missing


def require_plot_item(slots, item_id, action):
    item = ITEMS.get(item_id)
    if not item or item.get("plotAction") != action:
        raise InventoryError("这个物品不能进行该地块操作")
    if not any(slot and slot["itemId"] == item_id and slot["quantity"] > 0 for slot in slots):
        raise InventoryError(f"背包中没有{item['name']}")
