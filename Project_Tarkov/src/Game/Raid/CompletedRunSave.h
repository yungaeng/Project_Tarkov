#pragma once
#include "../../Core/RuntimePaths.h"
#include <filesystem>
#include <string>
#include <vector>
#include <algorithm>

inline bool DeleteCompletedRunSave(std::string& message)
{
    const auto root=RuntimePaths::SaveRoot();std::error_code error;
    if(!std::filesystem::exists(root,error)){if(!error)return true;message="저장 폴더를 확인하지 못했습니다.";return false;}
    std::vector<std::filesystem::path> files;
    for(std::filesystem::directory_iterator it(root,error),end;!error&&it!=end;it.increment(error)){
        const auto name=it->path().filename().string(),extension=it->path().extension().string();
        if(name.rfind("hideout.",0)!=0 || (extension!=".txt"&&extension!=".tmp"))continue;
        if(it->is_regular_file(error))files.push_back(it->path());
    }
    if(error){message="회차 저장 목록을 확인하지 못했습니다.";return false;}
    // Remove recoverable copies first. A failure leaves the canonical save
    // available for a retry; never recurse into the save root or unrelated data.
    std::stable_sort(files.begin(),files.end(),[](const auto& a,const auto& b){return a.filename()!="hideout.txt"&&b.filename()=="hideout.txt";});
    for(const auto& path:files){
        if(path.parent_path().lexically_normal()!=root.lexically_normal()){message="저장 경로가 올바르지 않습니다.";return false;}
        std::filesystem::remove(path,error);
        if(error){message="회차 저장을 삭제하지 못했습니다. 다시 시도하세요.";return false;}
    }
    message.clear();return true;
}
