#pragma once
#include "../World/IndustrialZone.h"
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <filesystem>
#include <functional>

class EndingPath {
    std::vector<glm::vec3> points;
    std::size_t next=0;
public:
    void SetPoints(std::vector<glm::vec3> route) {
        if(route.size()<2 || route.size()>64)throw std::runtime_error("Invalid ending route size");
        for(std::size_t i=0;i<route.size();++i) {
            const auto p=route[i];
            if(!std::isfinite(p.x)||!std::isfinite(p.y)||!std::isfinite(p.z) ||
                (i>0 && glm::length(p-route[i-1])<.01f))throw std::runtime_error("Invalid ending route point");
        }
        points=std::move(route);next=0;
    }
    void Load(const std::filesystem::path& file,const IndustrialZone::Poi& checkpoint,const std::function<float(float,float)>& ground={}) {
        std::ifstream in(file);std::string tag,line;int version=0;
        if(!(in>>tag>>version)||tag!="ROUTE"||version!=1)throw std::runtime_error("Invalid checkpoint route header");
        std::vector<glm::vec3> loaded;std::getline(in,line);
        while(std::getline(in,line)) {
            std::istringstream row(line);glm::vec3 point;std::string extra;
            if(!(row>>tag)||tag[0]=='#')continue;
            if(tag!="point"||!(row>>point.x>>point.y>>point.z)||(row>>extra)||
                !std::isfinite(point.x)||!std::isfinite(point.y)||!std::isfinite(point.z)||loaded.size()>=64)
                throw std::runtime_error("Invalid checkpoint route point: "+line);
            auto world=IndustrialZone::ToWorld(checkpoint,point);
            if(ground && point.y==0) {const float height=ground(world.x,world.z);if(std::isfinite(height))world.y=height;}
            if(!loaded.empty() && glm::length(world-loaded.back())<.01f)throw std::runtime_error("Duplicate checkpoint route point");
            loaded.push_back(world);
        }
        if(loaded.size()<2)throw std::runtime_error("Checkpoint route needs at least two points");
        SetPoints(std::move(loaded));
    }
    bool Complete() const{return !points.empty() && next==points.size();}
    glm::vec3 Target() const{return points.at(next);}
    bool Arrive(glm::vec3 position,float radius=.15f) {
        if(Complete()||points.empty())return false;
        const auto delta=position-points[next];
        if(glm::length(glm::vec2(delta.x,delta.z))>radius || std::abs(delta.y)>.4f)return false;
        ++next;return true;
    }
};
