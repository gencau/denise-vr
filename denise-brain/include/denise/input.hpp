#pragma once

#include <string>
#include <nlohmann/json.hpp>
#include <optional>

std::optional<nlohmann::json> interpretUtterance(const std::string& stream);
