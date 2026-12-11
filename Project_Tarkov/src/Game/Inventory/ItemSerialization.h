#pragma once
#include "Inventory.h"
#include <istream>
#include <ostream>
#include <utility>

// Shared by hideout inventories, floor loot and trader stock. Older versions
// omit this block and therefore migrate each loose garment as an empty container.
inline void WriteItemContents(std::ostream& out, const ItemStack& parent) {
    out << parent.contents.size() << '\n';
    for (const auto& item : parent.contents) {
        out << static_cast<int>(item.type) << ' ' << item.quantity << ' ' << item.slot << ' '
            << item.rounds << ' ' << item.magazineInserted << ' ' << static_cast<int>(item.fireMode) << '\n';
        WriteItemContents(out, item);
    }
}

inline bool SkipItemContents(std::istream& in,int depth=0) {
    int count=0;
    if(!(in>>count)||count<0||count>10000||depth>8)return false;
    for(int i=0;i<count;++i) {
        int type=0,quantity=0,slot=0,rounds=0,inserted=0,mode=0;
        if(!(in>>type>>quantity>>slot>>rounds>>inserted>>mode)||type<0||quantity<1||rounds<0||
            inserted<0||inserted>1||mode<0||mode>2||!SkipItemContents(in,depth+1))return false;
    }
    return true;
}

inline bool ReadItemContents(std::istream& in, ItemStack& parent, int depth = 0) {
    int count = 0;
    if (!(in >> count) || count < 0 || count > 12 ||
        (count && (!IsContainer(parent.type) || parent.quantity != 1 || depth >= 8))) return false;
    parent.contents.clear();
    for (int i = 0; i < count; ++i) {
        int type = -1, inserted = 0, mode = 0;
        ItemStack item{ItemType::Bandage, 0};
        if (!(in >> type >> item.quantity >> item.slot >> item.rounds >> inserted >> mode) ||
            type < 0 || inserted < 0 || inserted > 1 || mode < 0 || mode > 2) return false;
        if(type>=ItemTypeCount) {if(!SkipItemContents(in,depth+1))return false;continue;}
        item.type = static_cast<ItemType>(type);
        item.magazineInserted = inserted != 0;
        item.fireMode = static_cast<FireMode>(mode);
        if (!ReadItemContents(in, item, depth + 1)) return false;
        parent.contents.push_back(std::move(item));
    }
    return true; // Inventory::TryAdd/Wear validates quantities and grid occupancy.
}
