#pragma once
#include <iostream>
#include <string>
#include <fstream>
#include <sstream>
#include <mutex>
#include "RuntimePaths.h"
class Logger {
    static void Write(const char* level,const std::string& msg) noexcept {
        try {
            static std::mutex lock;std::lock_guard<std::mutex> guard(lock);
            const std::string line=std::string("[")+level+"] "+msg;
#ifdef _DEBUG
            std::cout<<line<<'\n';
#endif
            std::ofstream out(RuntimePaths::ExecutableRoot()/"Project_Tarkov.log",std::ios::app);
            out<<line<<'\n';
            if(std::string(level)=="ERROR") {
                std::ofstream error(RuntimePaths::ExecutableRoot()/"Project_Tarkov-error.log",std::ios::app);
                error<<line<<'\n';
            }
        }catch(...){}
    }
public:
    static void Init(){Info("Logger initialized");}
    static void Info(const std::string& msg){Write("INFO",msg);}
    static void Error(const std::string& msg){Write("ERROR",msg);}
    static void Shutdown(){Info("Logger shutdown");}
    class Line {
        std::ostringstream text;bool error;
    public:
        explicit Line(bool e):error(e){}
        ~Line(){if(error)Error(text.str());else Info(text.str());}
        template<class T> Line& operator<<(const T& value){text<<value;return *this;}
        Line& operator<<(std::ostream&(*fn)(std::ostream&)){fn(text);return *this;}
    };
    static Line Stream(bool error=false){return Line(error);}
};
