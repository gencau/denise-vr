#include <denise_nlu/scorer.hpp>

#include <cstdlib>
#include <iostream>
#include <string>

using deniseNlu::Candidate;
using deniseNlu::Error;
using deniseNlu::Scorer;

namespace
{

/// Keep checks active in Release builds, where the standard assert may be disabled.
void checkCondition(bool passed, const char* expression, int lineNumber)
{
    if (!passed)
    {
        std::cerr << "Check failed at line " << lineNumber << " for " << expression << '\n';
        std::exit(EXIT_FAILURE);
    }
}

#define CHECK(condition) checkCondition((condition), #condition, __LINE__)

// A zero intercept and zero coefficient for "sit" yield sigmoid(0) = 0.5.
// The negative coefficient on "don't" makes the second score smaller.
const std::string modelHeader = "DNLU1\twords1\tunit\tfull\t1\t2\t0\n";
const std::string sitFeature = "0\tf:sit\t1\t0\n";
const std::string testModel = modelHeader + sitFeature + "1\tf:don't\t1\t-1\n";
const Candidate sitRequest =
{
    "sit", "sit", "sit", 0, 3
};

/// Verify repeated calls remain independent and distinguish abstention from a score.
void checkRepeatedScoring()
{
    Scorer scorer;
    CHECK(scorer.score(sitRequest).error == Error::invalidModel);
    CHECK(scorer.loadBytes(testModel));
    const Candidate negatedRequest =
    {
        "don't sit", "sit", "sit", 6, 9
    };
    for (int repetition = 0; repetition < 100; ++repetition)
    {
        const auto directResult = scorer.score(sitRequest);
        CHECK(directResult.score == 0.5);
        CHECK(directResult.version == "unit");
        CHECK(directResult.error == Error::none);
        const auto negatedResult = scorer.score(negatedRequest);
        CHECK(negatedResult.score && *negatedResult.score < 0.5);
    }

    // The accented letter occupies two bytes, so the next word starts at byte 3.
    const Candidate multibytePrefix =
    {
        "é sit?", "sit", "sit", 3, 6
    };
    const Candidate unknownFeature =
    {
        "jump", "other", "jump", 0, 4
    };
    CHECK(scorer.score(multibytePrefix).score == 0.5);
    CHECK(scorer.score(unknownFeature).error == Error::noFeatures);
}

/// Reject missing IDs, mismatched phrases, partial words and invalid UTF-8 spans.
void checkInvalidCandidates()
{
    Scorer scorer;
    CHECK(scorer.loadBytes(testModel));
    const std::string oversizedText(4097, 'a');
    const Candidate invalidCandidates[] =
    {
        {
            "sit", "", "sit", 0, 3
        },
        {
            "sit", "sit", "sit", 0, 4
        },
        {
            "sit", "sit", "sit", 2, 1
        },
        {
            "sit", "sit", "hit", 0, 3
        },
        {
            "unsit", "sit", "sit", 2, 5
        },
        {
            "sitting", "sit", "sit", 0, 3
        },
        {
            "é sit", "sit", "sit", 1, 4
        },
        {
            "\xff sit", "sit", "sit", 2, 5
        },
        {
            "é", "sit", "\xc3", 0, 1
        },
        {
            "sit?", "sit", "sit?", 0, 4
        },
        {
            oversizedText, "sit", oversizedText, 0, 4097
        },
    };
    for (const auto& invalidCandidate : invalidCandidates)
    {
        const auto result = scorer.score(invalidCandidate);
        CHECK(result.error == Error::invalidInput && !result.score);
    }
}

/// Each malformed reload must clear the working model and prevent stale predictions.
void checkFailedReloads()
{
    Scorer scorer;
    const auto incompleteModel = modelHeader + sitFeature;
    const std::string invalidModels[] =
    {
        "",
        incompleteModel,
        testModel.substr(1),
        testModel + "junk",
        incompleteModel + "1\tf:sit\t1\t1\n",  // Duplicate feature name
        incompleteModel + "1\tf:x\t1\tnan\n",  // Nonfinite coefficient
        incompleteModel + "2\tf:y\t1\t0\n",    // Nonconsecutive index
        incompleteModel + "1\tf:x\tinf\t0\n",  // Infinite IDF
        incompleteModel + "1\tf:y\t0\t0\n",    // IDF below one
        std::string(8 * 1024 * 1024 + 1, 'a')
    };
    for (const auto& invalidModel : invalidModels)
    {
        CHECK(scorer.loadBytes(testModel));
        CHECK(!scorer.loadBytes(invalidModel));
        CHECK(!scorer.score(sitRequest).score);
    }
    CHECK(!scorer.load("missing.nlu"));
}

}

/// Exercise the public library without a trained model, Python or the brain.
int main()
{
    checkRepeatedScoring();
    checkInvalidCandidates();
    checkFailedReloads();
    return 0;
}
