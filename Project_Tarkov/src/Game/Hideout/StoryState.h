#pragma once
#include <array>
#include <cstdint>
#include <istream>
#include <ostream>
#include <string>

struct RoomState { bool locked=false, visitor=false; };
struct StoryState {
    bool hasPass=false, checkpointOpen=false, endingSeen=false;
    std::array<RoomState,4> rooms{};
    std::uint32_t LockedMask() const {
        std::uint32_t mask=0;
        for (unsigned i=0;i<rooms.size();++i) if(rooms[i].locked) mask|=1u<<i;
        return mask;
    }
    void Write(std::ostream& out) const {
        out<<"STORY 1 "<<hasPass<<' '<<checkpointOpen<<' '<<endingSeen<<' '<<rooms.size()<<'\n';
        for(const auto& room:rooms) out<<room.locked<<' '<<room.visitor<<'\n';
    }
    bool Read(std::istream& in) {
        StoryState next;std::string tag;int version=0,count=0,pass=0,gate=0,ending=0;
        if(!(in>>tag>>version>>pass>>gate>>ending>>count)||tag!="STORY"||version!=1||
            pass<0||pass>1||gate<0||gate>1||ending<0||ending>1||count<0||count>64)return false;
        next.hasPass=pass!=0;next.checkpointOpen=gate!=0;next.endingSeen=ending!=0;
        for(int i=0;i<count;++i){int locked=0,visitor=0;
            if(!(in>>locked>>visitor)||locked<0||locked>1||visitor<0||visitor>1)return false;
            if(i<4)next.rooms[i]={locked!=0,visitor!=0};
        }
        *this=next;return true;
    }
};
