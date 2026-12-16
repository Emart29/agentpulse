#![no_std]
//! AgentPulse snapshot attestations.
//!
//! Each day the AgentPulse publisher records the SHA-256 of that day's published dataset
//! (`docs/api/v1/sellers.json`) together with its headline totals. Anyone can read a snapshot
//! back, hash the JSON file themselves and check that the published numbers were not changed later.

use soroban_sdk::{contract, contracterror, contractimpl, contracttype, symbol_short, Address, BytesN, Env};

#[contracttype]
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Snapshot {
    /// UTC day of the snapshot as YYYYMMDD, e.g. 20261216.
    pub day: u32,
    /// SHA-256 of the published sellers.json for that day.
    pub digest: BytesN<32>,
    /// Agent payments counted (USDC contract transfers of at most 1 USDC to known sellers).
    pub payments: u64,
    /// USDC paid, in stroops (1 USDC = 10_000_000).
    pub usdc_stroops: i128,
    /// Distinct paying accounts.
    pub payers: u32,
    /// Sellers that have been paid at least once.
    pub sellers_paid: u32,
    /// Ledger sequence at which the snapshot was recorded.
    pub ledger: u32,
}

#[contracttype]
enum Key {
    Admin,
    Latest,
    Day(u32),
}

#[contracterror]
#[derive(Copy, Clone, Debug, Eq, PartialEq, PartialOrd, Ord)]
#[repr(u32)]
pub enum Error {
    /// A snapshot for this day already exists; snapshots are write-once.
    AlreadyRecorded = 1,
    /// The day must be later than the latest recorded day.
    NotNewer = 2,
    /// The day is not a valid YYYYMMDD date.
    BadDay = 3,
}

const TTL_THRESHOLD: u32 = 17_280 * 30; // about 30 days of ledgers
const TTL_EXTEND: u32 = 17_280 * 180; // about 180 days

#[contract]
pub struct Attest;

#[contractimpl]
impl Attest {
    pub fn __constructor(env: Env, admin: Address) {
        env.storage().instance().set(&Key::Admin, &admin);
    }

    /// Record the snapshot for `day`. Only the admin can publish, and each day can be recorded once.
    pub fn publish(
        env: Env,
        day: u32,
        digest: BytesN<32>,
        payments: u64,
        usdc_stroops: i128,
        payers: u32,
        sellers_paid: u32,
    ) -> Result<(), Error> {
        let admin: Address = env.storage().instance().get(&Key::Admin).unwrap();
        admin.require_auth();
        let (m, d) = ((day / 100) % 100, day % 100);
        if day < 2025_01_01 || !(1..=12).contains(&m) || !(1..=31).contains(&d) {
            return Err(Error::BadDay);
        }
        if env.storage().persistent().has(&Key::Day(day)) {
            return Err(Error::AlreadyRecorded);
        }
        if let Some(latest) = env.storage().instance().get::<_, u32>(&Key::Latest) {
            if day <= latest {
                return Err(Error::NotNewer);
            }
        }
        let snap = Snapshot { day, digest: digest.clone(), payments, usdc_stroops, payers, sellers_paid, ledger: env.ledger().sequence() };
        env.storage().persistent().set(&Key::Day(day), &snap);
        env.storage().persistent().extend_ttl(&Key::Day(day), TTL_THRESHOLD, TTL_EXTEND);
        env.storage().instance().set(&Key::Latest, &day);
        env.storage().instance().extend_ttl(TTL_THRESHOLD, TTL_EXTEND);
        env.events().publish((symbol_short!("snapshot"), day), (digest, payments, usdc_stroops));
        Ok(())
    }

    /// The snapshot recorded for `day`, if any.
    pub fn get(env: Env, day: u32) -> Option<Snapshot> {
        env.storage().persistent().get(&Key::Day(day))
    }

    /// The most recent snapshot, if any.
    pub fn latest(env: Env) -> Option<Snapshot> {
        let day: u32 = env.storage().instance().get(&Key::Latest)?;
        env.storage().persistent().get(&Key::Day(day))
    }

    pub fn admin(env: Env) -> Address {
        env.storage().instance().get(&Key::Admin).unwrap()
    }
}

#[cfg(test)]
mod test;
