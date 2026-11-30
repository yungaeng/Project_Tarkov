#pragma once
#include <array>
#include <cstdint>
#include <iomanip>
#include <istream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

// The 1127 branch wrote v25 with TRADING 2 and four personal-equipment records.
// The current branch's v24 instead has CHARACTERS 1 and personal vitals. Decode
// the old structure, then let the current loader validate the normalized data.
namespace LegacySave25 {
inline void Require(bool value,const char* error) {if(!value)throw std::runtime_error(error);}
struct ItemRecord {
    std::array<int,6> fields{};
    std::vector<ItemRecord> contents;
    void WriteContents(std::ostream& out) const {
        out<<contents.size()<<'\n';
        for(const auto& child:contents)child.Write(out);
    }
    void Write(std::ostream& out) const {
        for(int field:fields)out<<field<<' ';
        out<<'\n';WriteContents(out);
    }
    bool operator==(const ItemRecord& other) const {return fields==other.fields&&contents==other.contents;}
};
inline void ReadContents(std::istream& in,ItemRecord& parent,int depth=0) {
    int count=-1;
    Require(static_cast<bool>(in>>count)&&count>=0&&count<=12&&(!count||depth<8),"Invalid legacy container contents");
    for(int i=0;i<count;++i) {
        ItemRecord child;
        for(int& field:child.fields)Require(static_cast<bool>(in>>field),"Truncated legacy contents");
        ReadContents(in,child,depth+1);parent.contents.push_back(std::move(child));
    }
}
struct InventoryRecord {
    int capacity=0;
    std::vector<ItemRecord> items;
    void Write(std::ostream& out) const {
        out<<capacity<<' '<<items.size()<<'\n';
        for(const auto& item:items)item.Write(out);
    }
    bool operator==(const InventoryRecord& other) const {return capacity==other.capacity&&items==other.items;}
};
inline InventoryRecord ReadInventory(std::istream& in) {
    InventoryRecord result;int count=0;
    Require(static_cast<bool>(in>>result.capacity>>count) && result.capacity>=0 &&
        result.capacity<=1000000 && count>=0 && count<=1000000,"인벤토리 기록을 읽을 수 없습니다.");
    for(int i=0;i<count;++i) {
        ItemRecord item;
        for(int& field:item.fields) Require(static_cast<bool>(in>>field),"아이템 기록이 잘렸습니다.");
        Require(item.fields[0]>=0 && item.fields[0]<=17,"지원하지 않는 이전 아이템 ID입니다.");
        ReadContents(in,item);
        result.items.push_back(item);
    }
    return result;
}
inline bool Normalize(std::istream& in,std::string& result,std::string& error) {
    try {
        int appearance=0,rescued=0,rooms=0,locked=0,selected=0;
        std::uint32_t clothing=0;
        std::int64_t rubles=0;
        Require(static_cast<bool>(in>>appearance>>clothing>>rubles>>rescued>>rooms>>locked) &&
            appearance>=0 && appearance<=2,"이전 프로필 헤더를 읽을 수 없습니다.");
        if(appearance==1)appearance=0;
        const auto storage=ReadInventory(in),active=ReadInventory(in);
        std::array<InventoryRecord,16> furniture;
        for(auto& record:furniture) record=ReadInventory(in);
        std::array<float,9> health{};
        for(float& field:health)Require(static_cast<bool>(in>>field),"건강 기록이 잘렸습니다.");
        int floorCount=0;
        Require(static_cast<bool>(in>>floorCount) && floorCount>=0 && floorCount<=1000000,"바닥 아이템 수가 올바르지 않습니다.");
        std::ostringstream floor;floor<<std::setprecision(std::numeric_limits<float>::max_digits10)<<floorCount<<'\n';
        for(int i=0;i<floorCount;++i) {
            std::array<int,5> item{};std::array<float,3> position{};
            for(int& field:item)Require(static_cast<bool>(in>>field),"바닥 아이템 기록이 잘렸습니다.");
            for(float& field:position)Require(static_cast<bool>(in>>field),"바닥 위치 기록이 잘렸습니다.");
            ItemRecord contents;ReadContents(in,contents);
            for(int field:item)floor<<field<<' ';
            for(float field:position)floor<<field<<' ';
            floor<<'\n';contents.WriteContents(floor);
        }
        std::string marker;int tradingVersion=0;
        Require(static_cast<bool>(in>>marker>>tradingVersion) && marker=="TRADING" && tradingVersion==2,
            "이전 상점 저장 형식을 읽을 수 없습니다.");
        std::ostringstream trading;trading<<"TRADING 2\n";
        for(int i=0;i<3;++i) {
            int loyalty=0;Require(static_cast<bool>(in>>loyalty),"상점 신뢰도 기록이 잘렸습니다.");
            trading<<loyalty<<'\n';ReadInventory(in).Write(trading);
        }
        int quests=0;Require(static_cast<bool>(in>>quests) && quests>=0 && quests<=10000,"퀘스트 수가 올바르지 않습니다.");
        trading<<quests<<'\n';
        for(int i=0;i<quests;++i) {
            int id=0,status=0,count=0;
            Require(static_cast<bool>(in>>id>>status>>count),"퀘스트 기록이 잘렸습니다.");
            trading<<id<<' '<<status<<' '<<count<<'\n';
        }
        Require(static_cast<bool>(in>>selected) && selected>=0 && selected<3,"선택 캐릭터가 올바르지 않습니다.");
        struct Profile {int unlocked=0,locked=0,room=0,appearance=0;std::uint32_t mask=0;std::array<float,3> scale{};};
        std::array<Profile,3> profiles;
        for(auto& p:profiles)Require(static_cast<bool>(in>>p.unlocked>>p.locked>>p.room>>p.appearance>>p.mask
            >>p.scale[0]>>p.scale[1]>>p.scale[2]),"구조 인원 기록이 잘렸습니다.");
        std::array<std::uint32_t,4> masks{};
        std::array<InventoryRecord,4> equipment;
        for(int i=0;i<4;++i) {
            Require(static_cast<bool>(in>>masks[i]),"개인 장비 기록이 잘렸습니다.");
            equipment[i]=ReadInventory(in);
        }
        Require(static_cast<bool>(in>>marker) && marker=="END","저장 종료 표식이 없습니다.");
        Require(!(in>>marker),"저장 종료 뒤에 알 수 없는 데이터가 있습니다.");
        const int activeId=appearance==2?0:selected+1;
        Require(masks[activeId]==clothing && equipment[activeId]==active,
            "활성 장비와 개인 장비가 일치하지 않습니다. 원본을 보존했습니다.");
        std::ostringstream out;out<<std::setprecision(std::numeric_limits<float>::max_digits10);
        out<<appearance<<' '<<clothing<<' '<<rubles<<' '<<rescued<<' '<<rooms<<' '<<locked<<'\n';
        storage.Write(out);active.Write(out);
        for(const auto& record:furniture)record.Write(out);
        for(float field:health)out<<field<<' ';
        out<<'\n'<<floor.str()<<trading.str()<<selected<<'\n';
        for(int i=0;i<3;++i) {
            const auto& p=profiles[i];
            out<<p.unlocked<<' '<<p.locked<<' '<<p.room<<' '<<p.appearance<<' '<<masks[i+1]<<' '
                <<p.scale[0]<<' '<<p.scale[1]<<' '<<p.scale[2]<<'\n';
        }
        const auto scaleFor=[&](int id) {return id==0?std::array<float,3>{{1,1,1}}:profiles[id-1].scale;};
        const auto scale=scaleFor(activeId);
        out<<"CHARACTERS 1 "<<activeId<<' '<<scale[0]<<' '<<scale[1]<<' '<<scale[2]<<'\n';
        for(int id=0;id<4;++id) {
            if(id==activeId)continue;
            const auto personalScale=scaleFor(id);
            out<<id<<' '<<masks[id]<<' '<<personalScale[0]<<' '<<personalScale[1]<<' '<<personalScale[2]<<'\n';
            equipment[id].Write(out);
            // v25 has only the active character's health; other characters use
            // the normal full-health defaults rather than copying active wounds.
            out<<"100 100 100 100 100 100 100 100 100\n";
        }
        out<<"END\n";result=out.str();return true;
    } catch(const std::runtime_error& failure) {error=failure.what();return false;}
}
}
